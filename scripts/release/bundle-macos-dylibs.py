#!/usr/bin/env python3
"""Bundle non-system Mach-O dylibs into a macOS .app bundle and re-sign it.

Walks LC_LOAD_DYLIB / LC_LOAD_WEAK_DYLIB / LC_REEXPORT_DYLIB / LC_LAZY_LOAD_DYLIB
dependencies recursively via `otool -l`, copies all non-system libraries
(e.g., Homebrew SDL2, SDL2_ttf, libpng, freetype, harfbuzz, brotli, etc.) into
Contents/Frameworks, rewrites install names to @executable_path/../Frameworks/
and @loader_path/, strips build-machine rpaths, verifies zero external library
references remain, and ad-hoc signs all Mach-O binaries and the .app bundle for
Apple Silicon compatibility.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import stat
import subprocess
import sys
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

LOAD_DYLIB_CMDS = {
    "LC_LOAD_DYLIB",
    "LC_LOAD_WEAK_DYLIB",
    "LC_REEXPORT_DYLIB",
    "LC_LAZY_LOAD_DYLIB",
}
WEAK_DYLIB_CMD = "LC_LOAD_WEAK_DYLIB"

SYSTEM_PREFIXES = (
    "/System/Library/",
    "/usr/lib/",
)

FORBIDDEN_RPATH_PREFIXES = (
    "/opt/homebrew",
    "/usr/local",
    "/Users/",
)

CMD_RE = re.compile(r"^\s*cmd\s+(\S+)\s*$")
NAME_RE = re.compile(r"^\s*name\s+(.+?)\s+\(offset\s+\d+\)\s*$")
PATH_RE = re.compile(r"^\s*path\s+(.+?)\s+\(offset\s+\d+\)\s*$")


def run_cmd(cmd: List[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, text=True, capture_output=True)
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"Command failed ({proc.returncode}): {' '.join(cmd)}\n"
            f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )
    return proc


def is_system_lib(path: str) -> bool:
    return path.startswith(SYSTEM_PREFIXES)


def parse_otool_l(output: str) -> Tuple[Optional[str], List[Tuple[str, str]], List[str]]:
    """Return (dylib_id, [(cmd, dep_path), ...], [rpath, ...]) from `otool -l` output."""
    dylib_id: Optional[str] = None
    deps: List[Tuple[str, str]] = []
    seen_deps: Set[Tuple[str, str]] = set()
    rpaths: List[str] = []

    current_cmd: Optional[str] = None
    for line in output.splitlines():
        m_cmd = CMD_RE.match(line)
        if m_cmd:
            current_cmd = m_cmd.group(1)
            continue

        if current_cmd == "LC_ID_DYLIB":
            m_name = NAME_RE.match(line)
            if m_name:
                if dylib_id is None:
                    dylib_id = m_name.group(1)
                current_cmd = None
        elif current_cmd in LOAD_DYLIB_CMDS:
            m_name = NAME_RE.match(line)
            if m_name:
                pair = (current_cmd, m_name.group(1))
                if pair not in seen_deps:
                    seen_deps.add(pair)
                    deps.append(pair)
                current_cmd = None
        elif current_cmd == "LC_RPATH":
            m_path = PATH_RE.match(line)
            if m_path:
                rpaths.append(m_path.group(1))
                current_cmd = None

    return dylib_id, deps, rpaths


def inspect_macho(path: Path) -> Tuple[Optional[str], List[Tuple[str, str]], List[str]]:
    proc = run_cmd(["otool", "-l", str(path)])
    return parse_otool_l(proc.stdout)


def dedupe_paths(paths: List[Path]) -> List[Path]:
    out: List[Path] = []
    seen: Set[str] = set()
    for p in paths:
        key = str(p)
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def expand_rpath(rpath: str, loader_dirs: List[Path], exe_dirs: List[Path]) -> List[Path]:
    if rpath == "@loader_path":
        return list(loader_dirs)
    if rpath.startswith("@loader_path/"):
        rel = rpath[len("@loader_path/") :]
        return [Path(os.path.normpath(str(d / rel))) for d in loader_dirs]
    if rpath == "@executable_path":
        return list(exe_dirs)
    if rpath.startswith("@executable_path/"):
        rel = rpath[len("@executable_path/") :]
        return [Path(os.path.normpath(str(d / rel))) for d in exe_dirs]
    return [Path(rpath)]


def resolve_dep(
    dep: str,
    orig_path: Path,
    found_path: Path,
    file_rpaths: List[str],
    main_rpaths: List[str],
    exe_dirs: List[Path],
    frameworks_dir: Path,
    fallback_search_dirs: List[Path],
) -> Optional[Path]:
    """Resolve a Mach-O dependency reference to an existing file on disk, or None if system."""
    if dep.startswith("/"):
        if is_system_lib(dep):
            return None
        cand = Path(dep)
        if cand.is_file():
            return cand
        return None

    loader_dirs = dedupe_paths([orig_path.parent, found_path.parent])
    candidates: List[Path] = []

    if dep.startswith("@loader_path/"):
        rel = dep[len("@loader_path/") :]
        for d in loader_dirs:
            candidates.append(Path(os.path.normpath(str(d / rel))))
        candidates.append(frameworks_dir / os.path.basename(rel))
    elif dep.startswith("@executable_path/"):
        rel = dep[len("@executable_path/") :]
        for d in exe_dirs:
            candidates.append(Path(os.path.normpath(str(d / rel))))
        candidates.append(frameworks_dir / os.path.basename(rel))
    elif dep.startswith("@rpath/"):
        rel = dep[len("@rpath/") :]
        for rp in file_rpaths + main_rpaths:
            for base in expand_rpath(rp, loader_dirs, exe_dirs):
                candidates.append(Path(os.path.normpath(str(base / rel))))
        for d in loader_dirs + fallback_search_dirs:
            candidates.append(Path(os.path.normpath(str(d / rel))))
    else:
        for d in loader_dirs + fallback_search_dirs:
            candidates.append(Path(os.path.normpath(str(d / dep))))

    for cand in dedupe_paths(candidates):
        if cand.is_file():
            real = Path(os.path.realpath(str(cand)))
            if is_system_lib(str(real)):
                return None
            return cand

    return None


def make_writable(path: Path) -> None:
    mode = path.stat().st_mode
    os.chmod(path, mode | stat.S_IWUSR | stat.S_IRUSR | stat.S_IXUSR)


def default_fallback_search_dirs() -> List[Path]:
    dirs: List[Path] = []
    brew = shutil.which("brew")
    if brew:
        proc = subprocess.run([brew, "--prefix"], text=True, capture_output=True)
        if proc.returncode == 0 and proc.stdout.strip():
            prefix = Path(proc.stdout.strip())
            dirs.append(prefix / "lib")
            if (prefix / "opt/sdl3/lib").is_dir():
                dirs.append(prefix / "opt/sdl3/lib")
    for p in ("/opt/homebrew/lib", "/opt/homebrew/opt/sdl3/lib", "/usr/local/lib", "/usr/local/opt/sdl3/lib"):
        path = Path(p)
        if path.is_dir():
            dirs.append(path)
    return dedupe_paths(dirs)


def find_runtime_dlopen_dylibs(
    bundled_names: Set[str],
    fallback_dirs: List[Path],
) -> List[Tuple[Path, str, List[str]]]:
    """Return [(src_path, target_name, [symlink_aliases]), ...] for known dlopen()-loaded libraries.

    Homebrew's `sdl2` formula ships `sdl2-compat`, whose libSDL2-2.0.0.dylib does
    not declare LC_LOAD_DYLIB on SDL3; instead, its static constructor (`dllinit`)
    calls `dlopen()` for `libSDL3.0.dylib` / `libSDL3.dylib` at launch time.
    """
    extras: List[Tuple[Path, str, List[str]]] = []
    has_sdl2 = any(name.startswith("libSDL2") and "ttf" not in name for name in bundled_names)
    if has_sdl2 and "libSDL3.0.dylib" not in bundled_names:
        for d in fallback_dirs:
            for cand_name in ("libSDL3.0.dylib", "libSDL3.dylib"):
                cand = d / cand_name
                if cand.is_file():
                    extras.append((cand, "libSDL3.0.dylib", ["libSDL3.dylib"]))
                    return extras
    return extras


def bundle_dylibs(
    binary: Path,
    frameworks_dir: Path,
    app_dir: Optional[Path] = None,
    extra_search_dirs: Optional[List[Path]] = None,
    extra_dylibs: Optional[List[Path]] = None,
    skip_codesign: bool = False,
) -> List[Path]:
    if not binary.is_file():
        raise FileNotFoundError(f"Binary not found: {binary}")

    frameworks_dir.mkdir(parents=True, exist_ok=True)
    make_writable(binary)

    fallback_dirs = dedupe_paths(
        (extra_search_dirs or []) + default_fallback_search_dirs()
    )
    exe_dirs = dedupe_paths([Path(os.path.realpath(str(binary))).parent, binary.resolve().parent])

    _, main_deps, main_rpaths = inspect_macho(binary)

    # Map realpath(src_dylib) -> bundled_filename in frameworks_dir
    real_to_bundled: Dict[Path, str] = {}
    bundled_to_real: Dict[str, Path] = {}
    # Store recorded rewrite plans: target_path -> [(old_dep, new_dep)]
    rewrite_changes: Dict[Path, List[Tuple[str, str]]] = {}
    rpaths_to_delete: Dict[Path, List[str]] = {}
    existing_rpaths: Dict[Path, List[str]] = {}
    created_symlinks: List[Tuple[str, str]] = []

    # Queue items: (target_in_bundle, orig_real_path, found_path, is_main)
    queue: deque[Tuple[Path, Path, Path, bool]] = deque()
    visited_targets: Set[Path] = set()

    def stage_dylib(resolved: Path, forced_name: Optional[str] = None) -> str:
        real_dep = Path(os.path.realpath(str(resolved)))
        if real_dep in real_to_bundled:
            return real_to_bundled[real_dep]
        bundled_name = forced_name or real_dep.name
        if bundled_name in bundled_to_real and bundled_to_real[bundled_name] != real_dep:
            raise RuntimeError(
                f"Filename collision for '{bundled_name}': "
                f"{bundled_to_real[bundled_name]} vs {real_dep}"
            )
        real_to_bundled[real_dep] = bundled_name
        bundled_to_real[bundled_name] = real_dep

        dst = frameworks_dir / bundled_name
        if dst.resolve() != real_dep.resolve():
            shutil.copy2(real_dep, dst)
        make_writable(dst)
        queue.append((dst, real_dep, resolved, False))
        return bundled_name

    queue.append((binary, Path(os.path.realpath(str(binary))), binary, True))
    for extra in extra_dylibs or []:
        if not extra.is_file():
            raise FileNotFoundError(f"Extra dylib not found: {extra}")
        stage_dylib(extra, forced_name=extra.name)

    def drain_queue() -> None:
        while queue:
            target, orig_real, found_path, is_main = queue.popleft()
            if target in visited_targets:
                continue
            visited_targets.add(target)

            _, deps, file_rpaths = inspect_macho(orig_real if not is_main else target)
            existing_rpaths[target] = list(file_rpaths)
            changes: List[Tuple[str, str]] = []

            for cmd, dep in deps:
                if is_system_lib(dep):
                    continue

                resolved = resolve_dep(
                    dep=dep,
                    orig_path=orig_real,
                    found_path=found_path,
                    file_rpaths=file_rpaths,
                    main_rpaths=main_rpaths,
                    exe_dirs=exe_dirs,
                    frameworks_dir=frameworks_dir,
                    fallback_search_dirs=fallback_dirs,
                )

                if resolved is None:
                    if dep.startswith("/") and is_system_lib(dep):
                        continue
                    if cmd == WEAK_DYLIB_CMD:
                        print(f"Warning: skipping unresolved weak dependency {dep} in {target}", file=sys.stderr)
                        continue
                    raise RuntimeError(
                        f"Could not resolve non-system dependency '{dep}' referenced by '{orig_real}'"
                    )

                real_dep = Path(os.path.realpath(str(resolved)))
                if is_system_lib(str(real_dep)):
                    continue

                bundled_name = stage_dylib(resolved)

                new_ref = (
                    f"@executable_path/../Frameworks/{bundled_name}"
                    if is_main
                    else f"@loader_path/{bundled_name}"
                )
                if dep != new_ref:
                    changes.append((dep, new_ref))

            rewrite_changes[target] = changes
            bad_rpaths = [
                rp for rp in file_rpaths if rp.startswith(FORBIDDEN_RPATH_PREFIXES)
            ]
            if bad_rpaths:
                rpaths_to_delete[target] = bad_rpaths

    drain_queue()

    # Auto-bundle known runtime dlopen() dependencies (e.g. sdl2-compat -> libSDL3.0.dylib)
    for src_path, target_name, aliases in find_runtime_dlopen_dylibs(
        set(bundled_to_real.keys()), fallback_dirs
    ):
        staged_name = stage_dylib(src_path, forced_name=target_name)
        for alias in aliases:
            if alias != staged_name:
                created_symlinks.append((alias, staged_name))
    drain_queue()

    # Apply Mach-O install_name_tool rewrites
    bundled_dylibs = sorted(frameworks_dir / name for name in bundled_to_real.keys())

    for dylib in bundled_dylibs:
        make_writable(dylib)
        expected_id = f"@loader_path/{dylib.name}"
        cur_id, _, _ = inspect_macho(dylib)
        if cur_id != expected_id:
            run_cmd(["install_name_tool", "-id", expected_id, str(dylib)])
        for old_dep, new_dep in rewrite_changes.get(dylib, []):
            run_cmd(["install_name_tool", "-change", old_dep, new_dep, str(dylib)])
        for rp in rpaths_to_delete.get(dylib, []):
            run_cmd(["install_name_tool", "-delete_rpath", rp, str(dylib)])
        if dylib.name.startswith("libSDL2") and "@loader_path" not in existing_rpaths.get(dylib, []):
            run_cmd(["install_name_tool", "-add_rpath", "@loader_path", str(dylib)])

    for old_dep, new_dep in rewrite_changes.get(binary, []):
        run_cmd(["install_name_tool", "-change", old_dep, new_dep, str(binary)])
    for rp in rpaths_to_delete.get(binary, []):
        run_cmd(["install_name_tool", "-delete_rpath", rp, str(binary)])
    if "@executable_path/../Frameworks" not in existing_rpaths.get(binary, []):
        run_cmd(["install_name_tool", "-add_rpath", "@executable_path/../Frameworks", str(binary)])

    # Create relative symlink aliases for dlopen()-loaded libraries (e.g., libSDL3.dylib -> libSDL3.0.dylib)
    for alias, target_name in created_symlinks:
        link_path = frameworks_dir / alias
        if link_path.exists() or link_path.is_symlink():
            link_path.unlink()
        os.symlink(target_name, link_path)

    # Strict verification: zero external non-system references or Homebrew rpaths
    verify_bundle_links(binary, frameworks_dir, bundled_dylibs)

    # Ad-hoc code signing (required on Apple Silicon after install_name_tool edits)
    if not skip_codesign:
        for dylib in bundled_dylibs:
            run_cmd(["codesign", "--force", "--sign", "-", str(dylib)])
        run_cmd(["codesign", "--force", "--sign", "-", str(binary)])
        if app_dir is not None:
            run_cmd(["codesign", "--force", "--sign", "-", str(app_dir)])

        for dylib in bundled_dylibs:
            run_cmd(["codesign", "--verify", "--verbose=2", str(dylib)])
        run_cmd(["codesign", "--verify", "--verbose=2", str(binary)])
        if app_dir is not None:
            run_cmd(["codesign", "--verify", "--strict", "--verbose=2", str(app_dir)])

    return bundled_dylibs


def verify_bundle_links(
    binary: Path,
    frameworks_dir: Path,
    bundled_dylibs: List[Path],
) -> None:
    errors: List[str] = []

    def check_target(target: Path, is_main: bool) -> None:
        dylib_id, deps, rpaths = inspect_macho(target)
        if not is_main:
            expected_id = f"@loader_path/{target.name}"
            if dylib_id != expected_id:
                errors.append(f"{target.name}: LC_ID_DYLIB is '{dylib_id}', expected '{expected_id}'")
        for rp in rpaths:
            if rp.startswith(FORBIDDEN_RPATH_PREFIXES):
                errors.append(f"{target.name}: forbidden LC_RPATH remains: '{rp}'")
        expected_prefix = "@executable_path/../Frameworks/" if is_main else "@loader_path/"
        for _, dep in deps:
            if is_system_lib(dep):
                continue
            if not dep.startswith(expected_prefix):
                errors.append(f"{target.name}: non-relocated dependency '{dep}'")
                continue
            ref_name = dep[len(expected_prefix) :]
            if not (frameworks_dir / ref_name).is_file():
                errors.append(
                    f"{target.name}: bundled dependency missing on disk: {frameworks_dir / ref_name}"
                )

    check_target(binary, is_main=True)
    for dylib in bundled_dylibs:
        check_target(dylib, is_main=False)

    if errors:
        raise RuntimeError(
            "macOS bundle linkage verification failed:\n  - " + "\n  - ".join(errors)
        )


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path, help="Path to main Mach-O executable inside .app/Contents/MacOS/")
    parser.add_argument("--frameworks-dir", required=True, type=Path, help="Path to .app/Contents/Frameworks")
    parser.add_argument("--app", type=Path, default=None, help="Optional path to .app bundle for final ad-hoc signing & verification")
    parser.add_argument("--search-dir", action="append", type=Path, default=[], help="Extra library search directory")
    parser.add_argument("--extra-dylib", action="append", type=Path, default=[], help="Extra dlopen()-loaded dylib to bundle")
    parser.add_argument("--skip-codesign", action="store_true", help="Skip codesign steps (for unit testing only)")
    args = parser.parse_args(argv)

    bundled = bundle_dylibs(
        binary=args.binary,
        frameworks_dir=args.frameworks_dir,
        app_dir=args.app,
        extra_search_dirs=args.search_dir,
        extra_dylibs=args.extra_dylib,
        skip_codesign=args.skip_codesign,
    )
    print(f"Bundled {len(bundled)} dylibs into {args.frameworks_dir}:")
    for p in bundled:
        print(f"  - {p.name}")
    print("Verification passed: zero non-system external library references remain.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
