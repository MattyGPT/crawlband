#!/usr/bin/env python3
"""
CrawlBand / FrogComposband data & keymap integrity validator.

Standalone (Python 3 standard library only).  Run from the repository root:

    python3 scripts/validate_data.py            # summary + first findings per check
    python3 scripts/validate_data.py -v         # print every finding
    python3 scripts/validate_data.py --root /path/to/checkout

Exit status is 0 when there are no hard errors (FAIL), 1 otherwise.
Warnings (WARN) and informational notes (INFO) never change the exit status.

Checks
------
 1. misc.txt headroom      lib/edit/misc.txt caps vs. actual record counts / max ids
 2. d_info.txt cross-refs  FINAL_GUARDIAN / INITIAL_GUARDIAN / FINAL_ARTIFACT / FINAL_EGO /
                           FINAL_OBJECT_<tval>_<sval> / SUBSTITUTE_<id> point at real records
 3. quest wiring           q_info.txt <-> q_*.txt, SUBSTITUTE_<id>, W:<dungeon>, G: goals,
                           $QUEST<id> tests, and MON(...)/ART(...) in lib/edit/*.txt resolve
 4. lib/file/mon*.txt      N:<id>:<name> blocks exist in r_info.txt and the label matches
 5. lib/pref               graf-new.prf tile coverage / duplicate / orphan keys and
                           pref-key.prf duplicate or conflicting key bindings
 6. CrawlBand invariants   branding, $PARODY, ASCII, M1-M4 sets/egos/monsters/d_info H:/R:
 7. DCSS 32x32 tileset     CC0 atlases, tiles_index.txt bounds, 100% tiles-dcss32.prf coverage

The name-matching rules for MON()/ART() mirror src/init1.c (parse_lookup_monster,
parse_lookup_artifact, _prep_name) so that "resolves here" == "resolves in the game".
"""

import argparse
import difflib
import json
import os
import re
import struct
import sys
from collections import defaultdict, OrderedDict

# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #

FAIL, WARN, INFO = "FAIL", "WARN", "INFO"


class Check:
    def __init__(self, number, title):
        self.number = number
        self.title = title
        self.findings = []          # (level, message)
        self.stats = []             # free-form summary lines

    def add(self, level, msg):
        self.findings.append((level, msg))

    def fail(self, msg):
        self.add(FAIL, msg)

    def warn(self, msg):
        self.add(WARN, msg)

    def info(self, msg):
        self.add(INFO, msg)

    def stat(self, msg):
        self.stats.append(msg)

    def count(self, level):
        return sum(1 for lv, _ in self.findings if lv == level)

    @property
    def status(self):
        if self.count(FAIL):
            return FAIL
        if self.count(WARN):
            return WARN
        return "PASS"


# --------------------------------------------------------------------------- #
# File helpers
# --------------------------------------------------------------------------- #

class Repo:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self._cache = {}

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def exists(self, *parts):
        return os.path.exists(self.path(*parts))

    def lines(self, *parts):
        """Return [(lineno, text)] with line endings stripped (handles CRLF)."""
        key = os.path.join(*parts)
        if key not in self._cache:
            with open(self.path(*parts), encoding="utf-8", errors="replace", newline="") as f:
                data = f.read()
            self._cache[key] = [(i + 1, l) for i, l in enumerate(data.replace("\r\n", "\n").replace("\r", "\n").split("\n"))]
        return self._cache[key]

    def text(self, *parts):
        return "\n".join(l for _, l in self.lines(*parts))


def data_lines(lines):
    """Yield (lineno, text) for non-blank, non-comment lines."""
    for no, l in lines:
        if not l or l[0] in "# \t":
            continue
        yield no, l


def to_int(s):
    try:
        return int(s.strip(), 0)
    except (ValueError, AttributeError):
        return None


# --------------------------------------------------------------------------- #
# Data model loaded from lib/edit
# --------------------------------------------------------------------------- #

class Data:
    """Everything the checks need, parsed once."""

    def __init__(self, repo):
        self.repo = repo
        self.load_misc()
        self.load_r_info()
        self.load_a_info()
        self.load_k_info()
        self.load_e_info()
        self.load_f_info()
        self.load_b_info()
        self.load_d_info()
        self.load_q_info()
        self.load_c_tables()

    # -- misc.txt ----------------------------------------------------------- #
    def load_misc(self):
        self.misc = OrderedDict()
        for no, l in data_lines(self.repo.lines("lib", "edit", "misc.txt")):
            m = re.match(r"^([A-Z]+):(\d+)\s*$", l)
            if m:
                self.misc[m.group(1)] = int(m.group(2))

    # -- r_info.txt --------------------------------------------------------- #
    def load_r_info(self):
        self.r = OrderedDict()          # id -> dict(name, flags, dchar, line, has_desc)
        self.r_dups = []
        cur = None
        for no, l in data_lines(self.repo.lines("lib", "edit", "r_info.txt")):
            if l.startswith("N:"):
                parts = l.split(":", 2)
                rid = to_int(parts[1]) if len(parts) > 1 else None
                if rid is None or len(parts) < 3:
                    cur = None
                    continue
                if rid in self.r:
                    self.r_dups.append((rid, no))
                cur = dict(id=rid, name=parts[2], flags=set(), dchar="", line=no, has_desc=False)
                self.r[rid] = cur
            elif cur is not None:
                if l.startswith("G:"):
                    cur["dchar"] = l[2:3]
                elif l.startswith("F:"):
                    cur["flags"].update(t for t in re.split(r"[\s|]+", l[2:]) if t)
                elif l.startswith("D:"):
                    cur["has_desc"] = True

    # -- a_info.txt --------------------------------------------------------- #
    def load_a_info(self):
        self.a = OrderedDict()
        self.a_dups = []
        cur = None
        for no, l in data_lines(self.repo.lines("lib", "edit", "a_info.txt")):
            if l.startswith("N:"):
                parts = l.split(":", 2)
                aid = to_int(parts[1]) if len(parts) > 1 else None
                if aid is None or len(parts) < 3:
                    cur = None
                    continue
                if aid in self.a:
                    self.a_dups.append((aid, no))
                cur = dict(id=aid, name=parts[2], flags=set(), tval=None, sval=None, line=no)
                self.a[aid] = cur
            elif cur is not None:
                if l.startswith("I:"):
                    p = l[2:].split(":")
                    if len(p) >= 2:
                        cur["tval"], cur["sval"] = to_int(p[0]), to_int(p[1])
                elif l.startswith("F:"):
                    cur["flags"].update(t for t in re.split(r"[\s|]+", l[2:]) if t)

    # -- k_info.txt --------------------------------------------------------- #
    def load_k_info(self):
        self.k = OrderedDict()          # idx -> dict(name, tval, sval)
        self.k_by_ts = {}               # (tval, sval) -> idx
        prev = None
        cur = None
        for no, l in data_lines(self.repo.lines("lib", "edit", "k_info.txt")):
            if l.startswith("N:"):
                parts = l.split(":")
                if len(parts) < 3:
                    cur = None
                    continue
                if parts[1] == "*":
                    idx = (prev + 1) if prev is not None else 0
                else:
                    idx = to_int(parts[1])
                    if idx is None:
                        cur = None
                        continue
                prev = idx
                cur = dict(idx=idx, name=parts[2], tval=None, sval=None, line=no)
                self.k[idx] = cur
            elif cur is not None and l.startswith("I:"):
                p = l[2:].split(":")
                if len(p) >= 2:
                    cur["tval"], cur["sval"] = to_int(p[0]), to_int(p[1])
                    if cur["tval"] is not None and cur["sval"] is not None:
                        self.k_by_ts.setdefault((cur["tval"], cur["sval"]), idx_of(cur))

    # -- e_info.txt --------------------------------------------------------- #
    def load_e_info(self):
        self.e = OrderedDict()
        self.e_dups = []
        for no, l in data_lines(self.repo.lines("lib", "edit", "e_info.txt")):
            if l.startswith("N:"):
                parts = l.split(":", 2)
                eid = to_int(parts[1]) if len(parts) > 1 else None
                if eid is None:
                    continue
                if eid in self.e:
                    self.e_dups.append((eid, no))
                self.e[eid] = dict(id=eid, name=parts[2] if len(parts) > 2 else "", line=no)

    # -- f_info.txt --------------------------------------------------------- #
    def load_f_info(self):
        self.f = OrderedDict()
        self.f_dups = []
        for no, l in data_lines(self.repo.lines("lib", "edit", "f_info.txt")):
            if l.startswith("N:"):
                parts = l.split(":", 2)
                fid = to_int(parts[1]) if len(parts) > 1 else None
                if fid is None:
                    continue
                if fid in self.f:
                    self.f_dups.append((fid, no))
                self.f[fid] = dict(id=fid, name=parts[2] if len(parts) > 2 else "", line=no)

    # -- b_info.txt --------------------------------------------------------- #
    def load_b_info(self):
        self.b = OrderedDict()
        for no, l in data_lines(self.repo.lines("lib", "edit", "b_info.txt")):
            if l.startswith("N:"):
                parts = l.split(":", 2)
                bid = to_int(parts[1]) if len(parts) > 1 else None
                if bid is not None:
                    self.b[bid] = dict(id=bid, name=parts[2] if len(parts) > 2 else "", line=no)

    # -- d_info.txt --------------------------------------------------------- #
    def load_d_info(self):
        self.d = OrderedDict()
        self.d_dups = []
        cur = None
        for no, l in data_lines(self.repo.lines("lib", "edit", "d_info.txt")):
            if l.startswith("N:"):
                parts = l.split(":", 2)
                did = to_int(parts[1]) if len(parts) > 1 else None
                if did is None:
                    cur = None
                    continue
                if did in self.d:
                    self.d_dups.append((did, no))
                cur = dict(id=did, name=parts[2] if len(parts) > 2 else "", flags=[],
                           hint="", reward="", line=no)
                self.d[did] = cur
            elif cur is not None:
                if l.startswith("F:"):
                    for tok in re.split(r"[\s|]+", l[2:]):
                        if tok:
                            cur["flags"].append((tok, no))
                elif l.startswith("H:"):
                    cur["hint"] = (cur["hint"] + " " + l[2:].strip()).strip()
                elif l.startswith("R:"):
                    cur["reward"] = (cur["reward"] + " " + l[2:].strip()).strip()

    # -- q_info.txt --------------------------------------------------------- #
    def load_q_info(self):
        self.q = OrderedDict()
        self.q_dups = []
        cur = None
        for no, l in data_lines(self.repo.lines("lib", "edit", "q_info.txt")):
            if l.startswith("N:"):
                parts = re.split(r"(?<!\\):", l[2:], maxsplit=2)
                qid = to_int(parts[0]) if parts else None
                if qid is None or len(parts) < 3:
                    cur = None
                    continue
                if qid in self.q:
                    self.q_dups.append((qid, no))
                cur = dict(id=qid, level=to_int(parts[1]), name=parts[2].replace("\\:", ":"),
                           flags=[], file=None, goal=None, dungeon=None, line=no)
                self.q[qid] = cur
            elif cur is not None:
                if l.startswith("T:"):
                    cur["flags"] = [t.strip() for t in l[2:].split("|") if t.strip()]
                elif l.startswith("F:"):
                    cur["file"] = l[2:].strip()
                elif l.startswith("G:"):
                    cur["goal"] = (l[2:].strip(), no)
                elif l.startswith("W:"):
                    cur["dungeon"] = (l[2:].strip(), no)

    # -- C-side tables we cross-check against ------------------------------- #
    def load_c_tables(self):
        defines = ""
        init1 = ""
        gfc = ""
        monspell = ""
        try:
            defines = self.repo.text("src", "defines.h")
            init1 = self.repo.text("src", "init1.c")
            if self.repo.exists("src", "gf.c"):
                gfc = self.repo.text("src", "gf.c")
            if self.repo.exists("src", "monspell.c"):
                monspell = self.repo.text("src", "monspell.c")
        except OSError:
            pass

        def _extract_c_str_array(src_txt, arr_name):
            m = re.search(r"static\s+cptr\s+" + re.escape(arr_name) + r"\s*\[[^\]]*\]\s*=\s*\{(.*?)\};", src_txt, re.S)
            if not m:
                return set()
            body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
            body = re.sub(r"//[^\n]*", "", body)
            return {s for s in re.findall(r'"([^"]*)"', body) if s and not s.startswith("XXX")}

        # Exact F: flag string tables parsed from src/init1.c
        self.c_r_flags = set()
        for arr in ("r_info_flags1", "r_info_flags2", "r_info_flags3",
                    "r_info_flags7", "r_info_flags8", "r_info_flags9", "r_info_flagsr"):
            self.c_r_flags |= _extract_c_str_array(init1, arr)
        self.c_obj_flags = _extract_c_str_array(init1, "k_info_flags") | _extract_c_str_array(init1, "k_info_gen_flags")
        self.c_d_flags = _extract_c_str_array(init1, "d_info_flags1")

        # Ego T: types from grab_one_ego_type_flag()
        self.c_ego_types = set()
        m_et = re.search(r"grab_one_ego_type_flag\([^)]*\)\s*\{(.*?)\n\}", init1, re.S)
        if m_et:
            self.c_ego_types = set(re.findall(r'streq\([^,]+,\s*"([A-Z0-9_]+)"\)', m_et.group(1)))

        # GF names, blow methods/effects, and named spells for r_info.txt B:/A:/S: validation
        self.c_gf_names = set(re.findall(r'\{\s*GF_\w+\s*,\s*"[^"]*"\s*,\s*\w+\s*,\s*[^,]+,\s*"([A-Z0-9_]+)"', gfc))
        m_al = re.search(r"_aliases\[\]\s*=\s*\{(.*?)\};", gfc, re.S)
        if m_al:
            self.c_gf_names |= set(re.findall(r'"([A-Z0-9_]+)"', m_al.group(1)))
        self.c_named_spells = set(re.findall(r'\{\s*"([A-Z0-9_]+)"\s*,\s*\{\s*MST_', monspell))
        self.c_blow_methods = _extract_c_str_array(init1, "r_info_blow_method")
        self.c_blow_effects = set(self.c_gf_names)
        m_be = re.search(r"_get_r_blow_effect\([^)]*\)\s*\{(.*?)\n\}", init1, re.S)
        if m_be:
            self.c_blow_effects |= set(re.findall(r'"([A-Z0-9_]+)"', m_be.group(1)))

        # Summon type keywords accepted by MON(<TYPE>)
        self.summon_keys = set(re.findall(r'\{\s*SUMMON_\w+\s*,\s*"[^"]*"\s*,\s*\w+\s*,\s*"[^"]*"\s*,\s*"([A-Z0-9_]+)"', init1))

        # DUNGEON_* ids
        self.dungeon_defs = {}
        for m in re.finditer(r"^#define\s+(DUNGEON_[A-Z_]+)\s+(\d+)\b", defines, re.M):
            name = m.group(1)
            if name.startswith("DUNGEON_MODE_") or name.startswith("DUNGEON_FEAT"):
                continue
            self.dungeon_defs[name] = int(m.group(2))

        # Numeric values of enum effect_e (valid FINAL_EGO values for FINAL_OBJECT devices)
        self.effect_values = set()
        m = re.search(r"enum\s+effect_e\s*\{(.*?)\};", defines, re.S)
        if m:
            body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
            body = re.sub(r"//[^\n]*", "", body)
            val = -1
            for tok in body.split(","):
                tok = tok.strip()
                if not tok:
                    continue
                mm = re.match(r"^(\w+)\s*=\s*(\w+)$", tok)
                if mm:
                    v = to_int(mm.group(2))
                    val = v if v is not None else val + 1
                else:
                    val += 1
                self.effect_values.add(val)


def idx_of(rec):
    return rec["idx"]


# --------------------------------------------------------------------------- #
# Name resolution mirroring src/init1.c
# --------------------------------------------------------------------------- #

def prep_name_aux(src):
    i = 0
    while i < len(src) and src[i] in " &[(":
        i += 1
    return "".join(c.lower() for c in src[i:] if c not in "~])")


def prep_name(src):
    return "^" + prep_name_aux(src) + "$"


class Resolver:
    def __init__(self, data):
        self.data = data
        self.mon_names = [(rid, prep_name(r["name"])) for rid, r in data.r.items() if rid >= 1]
        self.dchars = {r["dchar"] for r in data.r.values() if r["dchar"]}
        self.art_names = []
        for aid, a in data.a.items():
            if aid < 1:
                continue
            if "FULL_NAME" in a["flags"]:
                self.art_names.append((aid, prep_name(a["name"])))
            else:
                kidx = data.k_by_ts.get((a["tval"], a["sval"]))
                kname = data.k[kidx]["name"] if kidx is not None else ""
                self.art_names.append((aid, "^" + prep_name_aux(kname) + " " + prep_name_aux(a["name"]) + "$"))
        self.dungeon_names = [(did, prep_name(d["name"])) for did, d in data.d.items() if did >= 1]

    def monster(self, spec):
        """Return a human description if MON(spec) resolves, else None."""
        spec = spec.strip()
        if spec == "*":
            return "random"
        if spec.isdigit():
            return "id" if int(spec) in self.data.r and int(spec) != 0 else None
        if len(spec) == 1 and spec in self.dchars:
            return "d_char"
        if spec in self.data.summon_keys:
            return "summon type"
        for rid, nm in self.mon_names:
            if spec in nm:
                return rid
        return None

    def artifact(self, spec):
        spec = spec.strip()
        if spec == "*":
            return "random"
        if spec.isdigit():
            return "id" if int(spec) in self.data.a else None
        for aid, nm in self.art_names:
            if spec in nm:
                return aid
        return None

    def dungeon(self, spec):
        spec = spec.strip()
        for did, nm in self.dungeon_names:
            if spec in nm:
                return did
        return None


# --------------------------------------------------------------------------- #
# Check 1: misc.txt headroom
# --------------------------------------------------------------------------- #

def check_misc(repo, data):
    c = Check(1, "misc.txt headroom")
    # misc key -> (description, record_count, max_id, indexing note)
    def mx(d, offset=0):
        return (max(d) + offset) if d else 0

    k_count = mx(data.k, 1)
    items = [
        ("R", "monsters (r_info.txt)", len(data.r), mx(data.r, 1)),
        ("K", "object kinds (k_info.txt)", len(data.k), k_count),
        ("A", "artifacts (a_info.txt)", len(data.a), mx(data.a, 1)),
        ("E", "egos (e_info.txt)", len(data.e), mx(data.e, 1)),
        ("F", "terrain (f_info.txt)", len(data.f), mx(data.f, 1)),
        ("B", "body types (b_info.txt)", len(data.b), mx(data.b, 1)),
        ("D", "dungeons (d_info.txt)", len(data.d), mx(data.d, 1)),
        ("Q", "quests (q_info.txt)", len(data.q), mx(data.q, 1)),
    ]
    for key, desc, count, needed in items:
        cap = data.misc.get(key)
        if cap is None:
            c.warn("misc.txt has no '%s:' cap line for %s" % (key, desc))
            continue
        spare = cap - needed
        pct = 100.0 * needed / cap if cap else 100.0
        c.stat("%s:%-5d %-28s records=%-5d needs>=%-5d spare=%-5d (%.0f%% used)"
               % (key, cap, desc, count, needed, spare, pct))
        if needed > cap:
            c.fail("%s:%d too small for %s: highest id needs a cap of at least %d" % (key, cap, desc, needed))
        elif spare < 5 or pct >= 95.0:
            c.warn("%s:%d is nearly full for %s (%d spare)" % (key, cap, desc, spare))
        elif pct >= 85.0:
            c.info("%s:%d is %.0f%% used by %s (%d spare)" % (key, cap, pct, desc, spare))

    # Wilderness map vs WX / WY
    wx, wy = data.misc.get("WX"), data.misc.get("WY")
    if wx and wy:
        section_rows = []
        cur = []
        for no, l in data_lines(repo.lines("lib", "edit", "w_info.txt")):
            if l.startswith("?:"):
                if cur:
                    section_rows.append(cur)
                cur = []
            elif l.startswith("W:D:"):
                cur.append(l[4:])
        if cur:
            section_rows.append(cur)
        for rows in section_rows:
            if len(rows) < 5:
                continue
            width = max(len(r) for r in rows)
            c.stat("w_info.txt wilderness map is %dx%d (caps WX:%d WY:%d)" % (width, len(rows), wx, wy))
            if width > wx or len(rows) > wy:
                c.fail("w_info.txt map %dx%d exceeds misc.txt WX:%d / WY:%d" % (width, len(rows), wx, wy))
            if len({len(r) for r in rows}) > 1:
                c.warn("w_info.txt map rows have inconsistent widths: %s" % sorted({len(r) for r in rows}))

    for kind, dups in (("r_info.txt", data.r_dups), ("a_info.txt", data.a_dups), ("e_info.txt", data.e_dups),
                       ("f_info.txt", data.f_dups), ("d_info.txt", data.d_dups), ("q_info.txt", data.q_dups)):
        for rid, no in dups:
            c.fail("%s:%d: duplicate record id %d" % (kind, no, rid))
    return c


# --------------------------------------------------------------------------- #
# Check 2: d_info.txt cross references
# --------------------------------------------------------------------------- #

DEVICE_TVALS = {55, 65, 66}     # TV_STAFF, TV_WAND, TV_ROD  (object_is_device in obj_kind.c)


def check_d_info(repo, data):
    c = Check(2, "d_info.txt cross-references")
    refs = 0
    for did, d in data.d.items():
        where = "d_info.txt:%d [%d %s]" % (d["line"], did, d["name"])
        final_obj_tval = None
        final_ego = None
        for tok, no in d["flags"]:
            m = re.match(r"^FINAL_GUARDIAN_(\d+)$", tok) or re.match(r"^INITIAL_GUARDIAN_(\d+)$", tok)
            if m:
                refs += 1
                rid = int(m.group(1))
                if rid not in data.r or rid == 0:
                    c.fail("%s: %s -> no such monster %d" % (where, tok, rid))
                continue
            m = re.match(r"^FINAL_ARTIFACT_(\d+)$", tok)
            if m:
                refs += 1
                if int(m.group(1)) not in data.a:
                    c.fail("%s: %s -> no such artifact %s" % (where, tok, m.group(1)))
                continue
            m = re.match(r"^FINAL_OBJECT_(\d+)_(\d+)$", tok)
            if m:
                refs += 1
                tv, sv = int(m.group(1)), int(m.group(2))
                final_obj_tval = tv
                if (tv, sv) not in data.k_by_ts:
                    c.fail("%s: %s -> no object kind with tval %d sval %d" % (where, tok, tv, sv))
                continue
            m = re.match(r"^FINAL_EGO_(\d+)$", tok)
            if m:
                refs += 1
                final_ego = int(m.group(1))
                continue
            m = re.match(r"^SUBSTITUTE_(\d+)$", tok)
            if m:
                refs += 1
                sid = int(m.group(1))
                if sid not in data.d or sid == 0:
                    c.fail("%s: %s -> no such dungeon %d" % (where, tok, sid))
                elif sid == did:
                    c.fail("%s: %s substitutes itself" % (where, tok))
                continue
        if final_ego is not None:
            if final_obj_tval is None:
                c.warn("%s: FINAL_EGO_%d without FINAL_OBJECT_*" % (where, final_ego))
            elif final_obj_tval in DEVICE_TVALS:
                # for devices FINAL_EGO is an EFFECT_* index, not an e_info id
                if data.effect_values and final_ego not in data.effect_values:
                    c.fail("%s: FINAL_EGO_%d is not an EFFECT_* value in defines.h (device FINAL_OBJECT)" % (where, final_ego))
            elif final_ego not in data.e:
                c.fail("%s: FINAL_EGO_%d -> no such ego type" % (where, final_ego))

    # d_info ids vs DUNGEON_* in defines.h (the header says ids must not change)
    defined_ids = set(data.dungeon_defs.values())
    for did, d in data.d.items():
        if did >= 1 and defined_ids and did not in defined_ids:
            c.info("d_info.txt:%d: dungeon %d (%s) has no DUNGEON_* constant in defines.h (fine for data-only dungeons)" % (d["line"], did, d["name"]))
    for name, val in sorted(data.dungeon_defs.items(), key=lambda kv: kv[1]):
        if val not in data.d and name != "DUNGEON_MAX":
            c.warn("defines.h: %s = %d has no record in d_info.txt" % (name, val))

    # Substitution graph: informational
    pairs = []
    for did, d in data.d.items():
        for tok, no in d["flags"]:
            m = re.match(r"^SUBSTITUTE_(\d+)$", tok)
            if m and int(m.group(1)) in data.d:
                sid = int(m.group(1))
                pairs.append("%s -> %s" % (d["name"], data.d[sid]["name"]))
    if pairs:
        c.info("dungeon substitutions: " + "; ".join(pairs))
    c.stat("dungeons=%d, cross-references checked=%d" % (len([d for d in data.d if d >= 1]), refs))
    return c


# --------------------------------------------------------------------------- #
# Check 3: quest wiring
# --------------------------------------------------------------------------- #

CALL_RE = re.compile(r"\b(MON|ART)\(([^()]*)\)")


def split_args(text, delim=","):
    """Mirror z_string_split()/trim_tokens(): quote-aware split, trim, unquote."""
    tokens, cur, quote = [], [], False
    for ch in text:
        if ch == '"':
            quote = not quote
        if not quote and ch in delim:
            tokens.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    tokens.append("".join(cur))
    out = []
    for t in tokens:
        t = t.strip(" ")
        if len(t) > 1 and t[0] == '"' and t[-1] == '"':
            t = t[1:-1]
        out.append(t)
    return out


def check_quests(repo, data, resolver):
    c = Check(3, "quest wiring & MON()/ART() references")
    edit_dir = repo.path("lib", "edit")
    q_files_disk = sorted(f for f in os.listdir(edit_dir) if re.match(r"^q_.*\.txt$", f) and f != "q_info.txt")
    referenced = defaultdict(list)          # file -> [quest ids]

    for qid, q in data.q.items():
        where = "q_info.txt:%d [Q%d %s]" % (q["line"], qid, q["name"])
        if q["file"]:
            referenced[q["file"]].append(qid)
            if not repo.exists("lib", "edit", q["file"]):
                c.fail("%s: F:%s does not exist" % (where, q["file"]))
        for fl in q["flags"]:
            m = re.match(r"^SUBSTITUTE_(\d+)$", fl)
            if m:
                sid = int(m.group(1))
                if sid not in data.q:
                    c.fail("%s: %s -> no such quest" % (where, fl))
                elif sid == qid:
                    c.fail("%s: %s substitutes itself" % (where, fl))
                elif not data.q[sid]["file"]:
                    c.warn("%s: substitute quest %d has no F: file" % (where, sid))
        if q["dungeon"]:
            spec, no = q["dungeon"]
            if resolver.dungeon(spec) is None:
                c.fail("q_info.txt:%d [Q%d]: W:%s matches no dungeon in d_info.txt" % (no, qid, spec))
        if q["goal"]:
            goal, no = q["goal"]
            m = re.match(r"^(KILL|FIND)\((.*)\)\s*$", goal)
            if not m:
                c.fail("q_info.txt:%d [Q%d]: unparseable goal G:%s" % (no, qid, goal))
            else:
                kind, args = m.group(1), split_args(m.group(2))
                spec = args[0]
                if kind == "KILL":
                    ok = spec != "*" and resolver.monster(spec) not in (None, "random", "summon type", "d_char")
                    if spec == "*":
                        ok = True           # RANDOM quests pick their target at runtime
                    if not ok:
                        c.fail("q_info.txt:%d [Q%d]: G:KILL(%s) matches no monster" % (no, qid, spec))
                else:
                    if resolver.artifact(spec) in (None, "random"):
                        c.fail("q_info.txt:%d [Q%d]: G:FIND(%s) matches no artifact" % (no, qid, spec))

    # Orphaned quest files
    for f in q_files_disk:
        if f not in referenced:
            c.warn("lib/edit/%s is not referenced by q_info.txt (dead file?)" % f)

    # Contents of q_*.txt: $QUEST<id> self-consistency
    for f in q_files_disk:
        if f not in referenced:
            continue
        ids = set(referenced[f])
        # a substituted quest's file keeps testing the id of the quest it stands in for
        for qid, q in data.q.items():
            for fl in q["flags"]:
                m = re.match(r"^SUBSTITUTE_(\d+)$", fl)
                if m:
                    sub = int(m.group(1))
                    if qid in ids:
                        ids.add(sub)
                    if sub in ids:
                        ids.add(qid)
        for no, l in repo.lines("lib", "edit", f):
            if l.startswith("?:"):
                for m in re.finditer(r"\$QUEST(\d+)", l):
                    if int(m.group(1)) not in ids:
                        c.warn("lib/edit/%s:%d: tests $QUEST%s but the file belongs to quest(s) %s"
                               % (f, no, m.group(1), sorted(ids)))

    # MON()/ART() everywhere in lib/edit (quests, rooms, vaults, towns, encounters)
    mon_ct = art_ct = 0
    for f in sorted(os.listdir(edit_dir)):
        if not f.endswith(".txt") or f == "r_info.txt":
            continue
        for no, l in repo.lines("lib", "edit", f):
            if not l or l[0] in "# \t":
                continue
            for m in CALL_RE.finditer(l):
                kind, args = m.group(1), split_args(m.group(2))
                if not args or not args[0]:
                    c.fail("lib/edit/%s:%d: empty %s()" % (f, no, kind))
                    continue
                if kind == "MON":
                    mon_ct += 1
                    if resolver.monster(args[0]) is None:
                        c.fail("lib/edit/%s:%d: MON(%s) matches no monster" % (f, no, args[0]))
                else:
                    art_ct += 1
                    if resolver.artifact(args[0]) is None:
                        c.fail("lib/edit/%s:%d: ART(%s) matches no artifact" % (f, no, args[0]))

    c.stat("quests=%d  quest files on disk=%d  MON() refs=%d  ART() refs=%d"
           % (len(data.q), len(q_files_disk), mon_ct, art_ct))
    return c


# --------------------------------------------------------------------------- #
# Check 4: lib/file/mon*.txt alignment
# --------------------------------------------------------------------------- #

MON_FILES = ["monfear.txt", "monspeak.txt", "monfrien.txt", "mondeath.txt"]
STOPWORDS = {"the", "of", "a", "an", "in", "and", "or", "to", "from", "for", "on", "at", "by", "with"}

# Labels that intentionally differ from the monster's current r_info.txt name.
# (Only the id after "N:" matters to the game; the name is a human-readable comment.)
KNOWN_ALIASES = {
    1005: "'Antharom' is the pre-rename name of Ansalom; the speech lines joke about it",
    1029: "'Baby satan' is the in-joke alias for Demonite (summons Cyberdemons)",
}


def norm_label(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def tokens(s):
    return {t for t in norm_label(s).split() if t not in STOPWORDS and len(t) >= 3}


def check_mon_files(repo, data):
    c = Check(4, "lib/file/mon*.txt id <-> name alignment")
    by_norm = defaultdict(list)
    for rid, r in data.r.items():
        by_norm[norm_label(r["name"])].append(rid)
    total = 0
    for fn in MON_FILES:
        if not repo.exists("lib", "file", fn):
            c.warn("lib/file/%s is missing" % fn)
            continue
        seen = {}
        for no, l in repo.lines("lib", "file", fn):
            if not l.startswith("N:"):
                continue
            parts = l.split(":", 2)
            sel = parts[1] if len(parts) > 1 else ""
            if sel in ("*", "M", "F") or not sel:
                continue
            rid = to_int(sel)
            if rid is None:
                c.fail("lib/file/%s:%d: bad monster selector %r" % (fn, no, sel))
                continue
            total += 1
            label = parts[2] if len(parts) > 2 else ""
            if rid in seen:
                c.warn("lib/file/%s:%d: monster %d listed again (first at line %d)" % (fn, no, rid, seen[rid]))
            seen[rid] = no
            if rid not in data.r or rid == 0:
                c.fail("lib/file/%s:%d: N:%d:%s -> no such monster id" % (fn, no, rid, label))
                continue
            actual = data.r[rid]["name"]
            where = "lib/file/%s:%d" % (fn, no)
            if not label.strip():
                continue                        # unlabeled block, id is authoritative
            a, b = norm_label(actual), norm_label(label)
            if a == b:
                continue
            if rid in KNOWN_ALIASES:
                c.info("%s: N:%d:%s is an accepted alias of '%s' (%s)" % (where, rid, label, actual, KNOWN_ALIASES[rid]))
                continue
            if a.startswith(b) or b.startswith(a):
                c.info("%s: label '%s' is an abbreviation of '%s' (id %d)" % (where, label, actual, rid))
                continue
            if a in b or b in a or (tokens(actual) & tokens(label)) \
                    or difflib.SequenceMatcher(None, a, b).ratio() >= 0.8:
                c.warn("%s: label '%s' differs slightly from r_info.txt name '%s' (id %d)" % (where, label, actual, rid))
                continue
            hint = ""
            other = by_norm.get(b) or [o for o in data.r if norm_label(data.r[o]["name"]).startswith(b)]
            if other:
                hint = "; label matches monster id %s (%s)" % (other[0], data.r[other[0]]["name"])
            c.fail("%s: N:%d:%s but id %d is '%s'%s" % (where, rid, label, rid, actual, hint))
    c.stat("monster blocks checked=%d across %d files" % (total, len(MON_FILES)))
    return c


# --------------------------------------------------------------------------- #
# Check 5: lib/pref graf-new.prf and pref-key.prf
# --------------------------------------------------------------------------- #

def check_pref(repo, data):
    c = Check(5, "lib/pref tile coverage & keymaps")

    # ---- graf-new.prf ---------------------------------------------------- #
    gp = ("lib", "pref", "graf-new.prf")
    if repo.exists(*gp):
        r_seen, k_seen, f_seen = defaultdict(list), defaultdict(list), defaultdict(list)
        for no, l in data_lines(repo.lines(*gp)):
            p = l.split(":")
            if l.startswith("R:") and len(p) >= 3:
                rid = to_int(p[1])
                if rid is not None:
                    r_seen[rid].append(no)
            elif l.startswith("K:") and len(p) >= 4:
                tv, sv = to_int(p[1]), to_int(p[2])
                if tv is not None and sv is not None:
                    k_seen[(tv, sv)].append(no)
            elif l.startswith("F:") and len(p) >= 3:
                fid = to_int(p[1])
                if fid is not None:
                    f_seen[(fid, "LIT" if l.rstrip().endswith(":LIT") else "")].append(no)

        real_r = {rid for rid in data.r if rid >= 1}
        real_k = set(data.k_by_ts)
        real_f = {fid for fid in data.f if fid >= 1}
        miss_r = sorted(real_r - set(r_seen))
        miss_k = sorted(real_k - set(k_seen) - {(0, 0)})
        miss_f = sorted(real_f - {fid for fid, _ in f_seen})
        c.stat("graf-new.prf monsters: %d/%d mapped (%.1f%%)  objects: %d/%d (%.1f%%)  terrain: %d/%d (%.1f%%)"
               % (len(real_r) - len(miss_r), len(real_r), 100.0 * (len(real_r) - len(miss_r)) / max(1, len(real_r)),
                  len(real_k) - len(miss_k), len(real_k), 100.0 * (len(real_k) - len(miss_k)) / max(1, len(real_k)),
                  len(real_f) - len(miss_f), len(real_f), 100.0 * (len(real_f) - len(miss_f)) / max(1, len(real_f))))
        if miss_r:
            c.warn("graf-new.prf has no tile for %d monsters (ids %d..%d), e.g. %s"
                   % (len(miss_r), miss_r[0], miss_r[-1], ", ".join("%d %s" % (i, data.r[i]["name"]) for i in miss_r[:3])))
        if miss_k:
            names = []
            for ts in miss_k[:3]:
                names.append("(%d,%d) %s" % (ts[0], ts[1], data.k[data.k_by_ts[ts]]["name"]))
            c.warn("graf-new.prf has no tile for %d object kinds, e.g. %s" % (len(miss_k), ", ".join(names)))
        if miss_f:
            c.info("graf-new.prf has no tile for %d terrain features (they may inherit via mimic)" % len(miss_f))
        for rid, nos in sorted(r_seen.items()):
            if len(nos) > 1:
                c.warn("graf-new.prf: duplicate R:%d at lines %s" % (rid, nos))
            if rid not in real_r:
                c.warn("graf-new.prf:%d: orphan R:%d (no such monster)" % (nos[0], rid))
        for ts, nos in sorted(k_seen.items()):
            if len(nos) > 1:
                c.warn("graf-new.prf: duplicate K:%d:%d at lines %s" % (ts[0], ts[1], nos))
            if ts not in real_k and ts != (0, 0):
                c.warn("graf-new.prf:%d: orphan K:%d:%d (no such object kind)" % (nos[0], ts[0], ts[1]))
        for key, nos in sorted(f_seen.items()):
            if len(nos) > 1:
                c.warn("graf-new.prf: duplicate F:%d%s at lines %s" % (key[0], ":" + key[1] if key[1] else "", nos))
            if key[0] not in real_f:
                c.warn("graf-new.prf:%d: orphan F:%d (no such terrain)" % (nos[0], key[0]))
    else:
        c.warn("lib/pref/graf-new.prf not found")

    # ---- dungeon.c _dispatch_command() <-> pref-key.prf cross-check ------ #
    dispatch_cases = {}                 # norm_key -> [lineno, ...]
    dungeon_c = ("src", "dungeon.c")
    if repo.exists(*dungeon_c):
        dlines = repo.lines(*dungeon_c)
        sw_idx = None
        for idx, (no, l) in enumerate(dlines):
            if "_dispatch_command(" in l and not l.strip().endswith(";"):
                for j in range(idx, len(dlines)):
                    if "switch (command_cmd)" in dlines[j][1]:
                        sw_idx = j
                        break
                break
        if sw_idx is not None:
            depth = 0
            in_sw = False
            case_re = re.compile(r"\bcase\s+(KTRL\('([^']+)'\)|'((?:\\.|[^'\\])+)'|([A-Z0-9_]+))\s*:")
            # Keys intercepted in src/util.c (request_command / repeat_check) before _dispatch_command()
            util_intercepted = {
                "\\": "src/util.c:3870 (bypass keymap 'Command:' prompt)",
                "^": "src/util.c:3882 (Control prefix 'Control:' prompt)",
                "'": "src/util.c:4216 (repeat_check 'Playback:' prompt)",
                '"': "src/util.c:4270 (repeat_check 'Record:' prompt)",
            }
            for idx in range(sw_idx, len(dlines)):
                no, l = dlines[idx]
                clean = re.sub(r"/\*.*?\*/", "", l)
                clean = re.sub(r"//.*", "", clean)
                if depth == 1:
                    for m in case_re.finditer(clean):
                        if m.group(2) is not None:
                            key = "^" + m.group(2).upper()
                        elif m.group(3) is not None:
                            raw = m.group(3)
                            if raw == "\\'":
                                key = "'"
                            elif raw == "\\\\":
                                key = "\\"
                            elif raw == "\\\"":
                                key = '"'
                            elif raw == "\\r":
                                key = "\\r"
                            elif raw == "\\n":
                                key = "\\n"
                            else:
                                key = raw
                        else:
                            sym = m.group(4)
                            if sym == "ESCAPE":
                                key = "\\e"
                            elif sym.startswith("SPECIAL_KEY_"):
                                continue
                            else:
                                key = sym
                        dispatch_cases.setdefault(key, []).append(no)
                        if key in util_intercepted:
                            c.fail("src/dungeon.c:%d: case %r is unreachable -- intercepted by %s"
                                   % (no, key, util_intercepted[key]))
                # Strip character & string literals before counting braces so '{' / '}' don't skew depth
                braces_only = re.sub(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"", "", clean)
                depth += braces_only.count("{") - braces_only.count("}")
                if in_sw and depth == 0:
                    break
                if depth > 0:
                    in_sw = True
            for key, nos in sorted(dispatch_cases.items()):
                if len(nos) > 1:
                    c.fail("src/dungeon.c: duplicate _dispatch_command case %r at lines %s" % (key, nos))
        else:
            c.warn("src/dungeon.c: could not locate _dispatch_command() switch (command_cmd)")

    # ---- pref-key.prf ---------------------------------------------------- #
    kp = ("lib", "pref", "pref-key.prf")
    if repo.exists(*kp):
        binds = defaultdict(list)       # (mode, key) -> [(action, lineno)]
        action, action_no = None, 0
        modes = {"0": "Original", "1": "Roguelike"}
        for no, l in data_lines(repo.lines(*kp)):
            if l.startswith("A:"):
                action, action_no = l[2:], no
            elif l.startswith("C:"):
                m = re.match(r"^C:(\d+):(.*)$", l)
                if not m:
                    c.fail("pref-key.prf:%d: malformed C: line %r" % (no, l))
                    continue
                if action is None:
                    c.fail("pref-key.prf:%d: C: line without preceding A: action" % no)
                    continue
                binds[(m.group(1), m.group(2))].append((action, no))
        per_mode = defaultdict(int)
        # Pre-dispatch commands handled before _dispatch_command() (e.g. 'n' = repeat_check)
        pre_dispatch = {"n"}
        for (mode, key), uses in sorted(binds.items()):
            per_mode[mode] += 1
            if len(uses) > 1:
                acts = {a for a, _ in uses}
                where = ", ".join("line %d (A:%s)" % (no, a) for a, no in uses)
                label = modes.get(mode, "keyset %s" % mode)
                if len(acts) > 1:
                    c.fail("pref-key.prf: %s key '%s' is bound to conflicting actions: %s" % (label, key, where))
                else:
                    c.warn("pref-key.prf: %s key '%s' is bound more than once to the same action: %s" % (label, key, where))
            if dispatch_cases:
                for act, no in uses:
                    if not act:
                        c.fail("pref-key.prf:%d: empty A: action for key %r" % (no, key))
                        continue
                    if act.startswith("\\r"):
                        lead = "\\r"
                    elif act.startswith("\\n"):
                        lead = "\\n"
                    elif act.startswith("\\e"):
                        lead = "\\e"
                    elif act.startswith("\\\\"):
                        lead = "\\"
                    elif len(act) >= 2 and act[0] == "^":
                        lead = "^" + act[1].upper()
                    else:
                        lead = act[0]
                    if lead not in dispatch_cases and lead not in pre_dispatch:
                        c.fail("pref-key.prf:%d: A:%s targets unhandled command %r (not in dungeon.c)" % (no, act, lead))

        # Check whether any Original/Roguelike keymap shadows a dungeon.c command without remapping it
        if dispatch_cases:
            # Known intentional legacy shadows in Roguelike/Original keysets (either aliases or
            # direction/alter keys whose original commands are accessible by another key or option)
            known_aliases = {
                "Y": "[",       # monster list
                "O": "]",       # object list
                "^O": "]",      # object list
                "^L": "l",      # look under monsters (accessible in look)
                "^E": "@",      # macros
                "^K": "Q",      # quit alias
                "^J": "\\r",    # newline/return
                "^Y": "^W",     # wizard toggle alias
                "y": "k",       # wipe unwanted items (roguelike uses k/d/autopick)
                "H": "^E",      # travel to interesting item (remapped to ^E in roguelike)
                "J": "(",       # resume travel (remapped to ( in roguelike)
                "k": "^D",      # destroy item (remapped to ^D in roguelike)
                "j": "S",       # jam door (remapped to S in roguelike)
                "b": "P",       # browse book (remapped to P in roguelike)
                "L": "W",       # locate player (remapped to W in roguelike)
                "B": "f",       # bash door (remapped to f in roguelike)
                "f": "t",       # fire (remapped to t in roguelike)
                "t": "T",       # take off (remapped to T in roguelike)
                "T": "^T",      # tunnel (remapped to ^T in roguelike)
                "l": "x",       # look (remapped to x in roguelike)
                "a": "z",       # aim wand (remapped to z in roguelike)
                "z": "a",       # zap rod (remapped to a in roguelike)
                "u": "Z",       # use staff (remapped to Z in roguelike)
                "U": "O",       # racial power (remapped to O in roguelike)
                "S": "#",       # search mode (remapped to # in roguelike)
                ".": ",",       # run/stay swap
                ",": ".",       # stay/run swap
                "Z": "{",       # inscribe alias
            }
            for mode, label in sorted(modes.items()):
                mapped_keys = {k for (m, k) in binds if m == mode}
                target_leads = set()
                for (m, k), uses in binds.items():
                    if m != mode:
                        continue
                    for act, _ in uses:
                        if act.startswith("\\r"):
                            target_leads.add("\\r")
                        elif len(act) >= 2 and act[0] == "^":
                            target_leads.add("^" + act[1].upper())
                        elif act:
                            target_leads.add(act[0])
                for cmd in sorted(dispatch_cases):
                    if cmd in mapped_keys and cmd not in target_leads and cmd not in known_aliases:
                        c.warn("pref-key.prf: %s keymap overrides dungeon.c command %r without remapping it" % (label, cmd))

        c.stat("dungeon.c commands=%d  pref-key.prf bindings: %s"
               % (len(dispatch_cases), ", ".join("%s=%d" % (modes.get(m, m), n) for m, n in sorted(per_mode.items()))))
    else:
        c.warn("lib/pref/pref-key.prf not found")
    return c


# --------------------------------------------------------------------------- #
# Check 6: CrawlBand branding, $PARODY & M1 content invariants
# --------------------------------------------------------------------------- #

def check_crawlband_invariants(repo, data):
    c = Check(6, "CrawlBand branding, $PARODY, ASCII & M1-M4 content")

    # 1. Splash banners in lib/file/news*.txt
    file_dir = repo.path("lib", "file")
    news_files = sorted(f for f in os.listdir(file_dir) if re.match(r"^news\d*\.txt$", f))
    for fn in news_files:
        lines = repo.lines("lib", "file", fn)
        first = lines[0][1] if lines else ""
        if "CrawlBand" not in first:
            c.fail("lib/file/%s:1: splash banner does not say CrawlBand (%r)" % (fn, first))
        elif "FroxComposband" in first or "FrogComposband" in first:
            c.fail("lib/file/%s:1: stale variant name in splash banner (%r)" % (fn, first))

    # 2. $PARODY expression wired in src/init1.c and used cleanly in q_*.txt
    init1_txt = repo.text("src", "init1.c")
    has_parody_expr = bool(re.search(r'streq\([^,]+,\s*"PARODY"\)', init1_txt))
    if not has_parody_expr:
        c.fail('src/init1.c: missing "$PARODY" expression handler in process_dungeon_file_expr()')

    edit_dir = repo.path("lib", "edit")
    parody_files = []
    for fn in sorted(os.listdir(edit_dir)):
        if not re.match(r"^q_.*\.txt$", fn) or fn == "q_info.txt":
            continue
        txt = repo.text("lib", "edit", fn)
        if "$PARODY" in txt:
            parody_files.append(fn)
            for no, l in repo.lines("lib", "edit", fn):
                if l.startswith("K:"):
                    kid = to_int(l[2:])
                    if kid is None or kid not in data.q:
                        c.fail("lib/edit/%s:%d: K:%s does not match any quest in q_info.txt" % (fn, no, l[2:]))
    if not parody_files:
        c.warn("no lib/edit/q_*.txt files reference $PARODY")

    # 3. Scroll of Warding (70, 63) & Quiver of Conservation (e_info 266)
    ward_idx = data.k_by_ts.get((70, 63))
    if ward_idx is None:
        c.fail("k_info.txt: missing Scroll of Warding (tval 70, sval 63)")
    elif data.k[ward_idx]["name"] != "Warding":
        c.fail("k_info.txt: (70, 63) expected 'Warding', found %r" % data.k[ward_idx]["name"])

    if 266 not in data.e or data.e[266]["name"] != "of Conservation":
        c.fail("e_info.txt: ego 266 expected 'of Conservation', found %r" % (data.e[266]["name"] if 266 in data.e else None))

    expected_wizstaff = {
        270: "of the Warped",
        271: "of the Energetic",
        272: "of the Flayed",
        273: "of Shielding",
        274: "of the Archmage",
        275: "of Chaos-Weaving",
    }
    for eid, ename in sorted(expected_wizstaff.items()):
        if eid not in data.e or data.e[eid]["name"] != ename:
            c.fail("e_info.txt: ego %d expected %r, found %r" % (eid, ename, data.e[eid]["name"] if eid in data.e else None))

    # 3b. M4 Clean-Room Content Pack: Artifact Sets (398..410), Tactical Egos (276..278),
    #     Tactical Monsters (1395..1404), d_info.txt H:/R: metadata, and init1.c parsers.
    expected_m4_sets = {
        398: "Golem Helm 'Aegis Core'",
        399: "Golem Plate 'Iron Bastion'",
        400: "Golem Gauntlets 'Piston Fist'",
        401: "Golem Greaves 'Treadplate'",
        402: "Wizardstaff 'Astral Conduit'",
        403: "Robe 'Starweave Mantle'",
        404: "Circlet 'Mind's Eye'",
        405: "Spear 'Skybreaker'",
        406: "Shield 'Stormwall'",
        407: "Cloak 'Galewing'",
        408: "Dagger 'Nightfang'",
        409: "Soft Leather Armour 'Umbral Shroud'",
        410: "Pair of Boots 'Silent Step'",
    }
    for aid, aname in sorted(expected_m4_sets.items()):
        if aid not in data.a:
            c.fail("a_info.txt: missing M4 set artifact %d (%s)" % (aid, aname))
        else:
            art = data.a[aid]
            if art["name"] != aname:
                c.fail("a_info.txt: artifact %d expected %r, found %r" % (aid, aname, art["name"]))
            if "FULL_NAME" not in art["flags"]:
                c.fail("a_info.txt: M4 set artifact %d (%s) missing FULL_NAME flag" % (aid, aname))
            if (art["tval"], art["sval"]) not in data.k_by_ts:
                c.fail("a_info.txt: M4 set artifact %d (%s) has unknown (tval=%s, sval=%s)"
                       % (aid, aname, art["tval"], art["sval"]))

    expected_m4_egos = {
        276: "of Bunkering",
        277: "Clawed",
        278: "of Ricochet",
    }
    for eid, ename in sorted(expected_m4_egos.items()):
        if eid not in data.e or data.e[eid]["name"] != ename:
            c.fail("e_info.txt: M4 ego %d expected %r, found %r"
                   % (eid, ename, data.e[eid]["name"] if eid in data.e else None))

    expected_m4_monsters = {
        1395: ("Rift Lancer", {"TACTICAL_WINDUP"}),
        1396: ("Solar Arcanist", {"TACTICAL_WINDUP"}),
        1397: ("Null-Weave Orb", {"SLOT_SUPPRESS"}),
        1398: ("Void Disruptor", {"SLOT_SUPPRESS"}),
        1399: ("Acid-Spore Turret", {"NEVER_MOVE"}),
        1400: ("Venom-Shred Basilisk", set()),
        1401: ("Harpoon Marauder", set()),
        1402: ("Ironclad Charger", set()),
        1403: ("Golem Forgemaster", {"UNIQUE", "GUARDIAN"}),
        1404: ("Apex Rift Warden", {"UNIQUE", "TACTICAL_WINDUP", "SLOT_SUPPRESS"}),
    }
    for rid, (rname, req_flags) in sorted(expected_m4_monsters.items()):
        if rid not in data.r:
            c.fail("r_info.txt: missing M4 tactical monster %d (%s)" % (rid, rname))
        else:
            mon = data.r[rid]
            if mon["name"] != rname:
                c.fail("r_info.txt: monster %d expected %r, found %r" % (rid, rname, mon["name"]))
            if not mon["has_desc"]:
                c.fail("r_info.txt: M4 monster %d (%s) missing D: description" % (rid, rname))
            missing_fl = sorted(req_flags - mon["flags"])
            if missing_fl:
                c.fail("r_info.txt: M4 monster %d (%s) missing required flag(s): %s"
                       % (rid, rname, ", ".join(missing_fl)))

    # d_info.txt H: (theme/resist hint) and R: (capstone reward summary) for all real dungeons
    real_dungeons = [d for did, d in data.d.items() if did >= 1]
    for d in real_dungeons:
        if not d["hint"]:
            c.fail("d_info.txt:%d [%d %s]: missing H: theme/resist hint" % (d["line"], d["id"], d["name"]))
        if not d["reward"]:
            c.fail("d_info.txt:%d [%d %s]: missing R: reward summary" % (d["line"], d["id"], d["name"]))

    # src/init1.c M4 parser wiring
    for sym in ('"TACTICAL_WINDUP"', '"SLOT_SUPPRESS"', "hint_offset", "reward_offset"):
        if sym not in init1_txt:
            c.fail("src/init1.c: missing M4 parser wiring for %s" % sym)

    # 3c. Strict C-parser flag, blow, aura, and spell validation against src/init1.c / gf.c / monspell.c
    flag_tokens_checked = 0
    if not data.c_r_flags or not data.c_obj_flags or not data.c_d_flags:
        c.fail("src/init1.c: failed to extract r_info_flags*/k_info_flags/d_info_flags1 tables")
    else:
        # r_info.txt: F:, B:, A:, S:
        cur_rec = ""
        for no, l in data_lines(repo.lines("lib", "edit", "r_info.txt")):
            if l.startswith("N:"):
                cur_rec = l
            elif l.startswith("F:"):
                for tok in (t.strip() for t in l[2:].split("|") if t.strip()):
                    flag_tokens_checked += 1
                    if tok == "FRIENDS" or tok.startswith("FRIENDS(") or re.match(r"^DUNGEON_\d+$", tok):
                        continue
                    if tok not in data.c_r_flags:
                        c.fail("lib/edit/r_info.txt:%d (%s): unknown monster F: flag %r" % (no, cur_rec, tok))
            elif l.startswith("B:") and data.c_blow_methods and data.c_blow_effects:
                parts = l[2:].split(":")
                mname = re.sub(r"\(.*\)$", "", parts[0].strip())
                if mname not in data.c_blow_methods:
                    c.fail("lib/edit/r_info.txt:%d (%s): unknown B: blow method %r" % (no, cur_rec, mname))
                for p in parts[1:]:
                    ename = re.sub(r"\(.*\)$", "", p.strip())
                    if ename not in data.c_blow_effects:
                        c.fail("lib/edit/r_info.txt:%d (%s): unknown B: blow effect %r" % (no, cur_rec, ename))
            elif l.startswith("A:") and data.c_gf_names:
                for p in l[2:].split(":"):
                    aname = re.sub(r"\(.*\)$", "", p.strip())
                    if aname not in data.c_gf_names:
                        c.fail("lib/edit/r_info.txt:%d (%s): unknown A: aura effect %r" % (no, cur_rec, aname))
            elif l.startswith("S:") and data.c_gf_names and data.c_named_spells:
                for tok in (t.strip() for t in l[2:].split("|") if t.strip()):
                    if re.match(r"^(1_IN_|FREQ_)\d+$", tok):
                        continue
                    sname = re.sub(r"\(.*\)$", "", tok).strip()
                    if sname.startswith("BR_") and "(" in tok and ")" in tok:
                        arg = tok[tok.index("(") + 1:tok.rindex(")")].strip()
                        if not re.match(r"^\d+%$", arg):
                            c.fail("lib/edit/r_info.txt:%d (%s): BR_* spell %r only accepts percentage args (e.g. 25%%)"
                                   % (no, cur_rec, tok))
                    if sname in data.c_named_spells:
                        continue
                    if sname.startswith("S_") and sname[2:] in data.summon_keys:
                        continue
                    if any(sname.startswith(p) and sname[len(p):] in data.c_gf_names for p in ("BR_", "BA_", "BO_", "JMP_")):
                        continue
                    c.fail("lib/edit/r_info.txt:%d (%s): unknown S: spell %r" % (no, cur_rec, tok))

        # a_info.txt, e_info.txt, k_info.txt: F: flags (and T: types in e_info.txt)
        for fn in ("a_info.txt", "e_info.txt", "k_info.txt"):
            cur_rec = ""
            for no, l in data_lines(repo.lines("lib", "edit", fn)):
                if l.startswith("N:"):
                    cur_rec = l
                elif l.startswith("F:"):
                    for tok in (t for t in re.split(r"[\s|]+", l[2:]) if t):
                        flag_tokens_checked += 1
                        if tok not in data.c_obj_flags:
                            c.fail("lib/edit/%s:%d (%s): unknown object F: flag %r" % (fn, no, cur_rec, tok))
                elif fn == "e_info.txt" and l.startswith("T:") and data.c_ego_types:
                    for tok in (t for t in re.split(r"[\s|]+", l[2:]) if t):
                        if tok not in data.c_ego_types:
                            c.fail("lib/edit/e_info.txt:%d (%s): unknown ego T: type %r" % (no, cur_rec, tok))

        # d_info.txt: F: dungeon flags & M: monster flags
        cur_rec = ""
        for no, l in data_lines(repo.lines("lib", "edit", "d_info.txt")):
            if l.startswith("N:"):
                cur_rec = l
            elif l.startswith("F:"):
                for tok in (t for t in re.split(r"[\s|]+", l[2:]) if t):
                    flag_tokens_checked += 1
                    if re.match(r"^(FINAL_ARTIFACT|FINAL_EGO|FINAL_GUARDIAN|INITIAL_GUARDIAN|PANTHEON|WILD_TYPE|SUBSTITUTE|MONSTER_DIV)_\d+$", tok):
                        continue
                    if re.match(r"^FINAL_OBJECT_\d+_\d+$", tok):
                        continue
                    if tok not in data.c_d_flags:
                        c.fail("lib/edit/d_info.txt:%d (%s): unknown dungeon F: flag %r" % (no, cur_rec, tok))
            elif l.startswith("M:"):
                for tok in (t for t in re.split(r"[\s|]+", l[2:]) if t):
                    flag_tokens_checked += 1
                    if tok.startswith("R_CHAR_"):
                        continue
                    if tok not in data.c_r_flags:
                        c.fail("lib/edit/d_info.txt:%d (%s): unknown dungeon M: monster flag %r" % (no, cur_rec, tok))

    # 4. Pure-ASCII check on src/*.c, primary CrawlBand help docs, and M4 lib/edit files (prevents UTF-8 mojibake)
    src_dir = repo.path("src")
    ascii_targets = [("src", fn) for fn in sorted(os.listdir(src_dir)) if fn.endswith(".c")]
    ascii_targets += [
        ("lib", "help", "start.txt"),
        ("lib", "help", "command.txt"),
        ("lib", "help", "commdesc.txt"),
        ("lib", "help", "tang.txt"),
        ("lib", "edit", "a_info.txt"),
        ("lib", "edit", "e_info.txt"),
        ("lib", "edit", "r_info.txt"),
        ("lib", "edit", "d_info.txt"),
    ]
    ascii_checked = 0
    for rel_parts in ascii_targets:
        if not repo.exists(*rel_parts):
            continue
        ascii_checked += 1
        with open(repo.path(*rel_parts), "rb") as f:
            raw = f.read()
        for lno, bline in enumerate(raw.splitlines(), 1):
            if any(b >= 0x80 for b in bline):
                c.fail("%s:%d: non-ASCII byte(s) found (causes mojibake in z-term/SDL2)" % ("/".join(rel_parts), lno))
                break

    c.stat("news banners=%d  $PARODY quests=%d (%s)  ASCII-checked=%d  F:/M: tokens=%d  M4: %d sets, %d egos, %d mons, %d/%d d_info H:/R:"
           % (len(news_files), len(parody_files), ", ".join(parody_files), ascii_checked, flag_tokens_checked,
              len(expected_m4_sets), len(expected_m4_egos), len(expected_m4_monsters),
              sum(1 for d in real_dungeons if d["hint"] and d["reward"]), len(real_dungeons)))
    return c


# --------------------------------------------------------------------------- #
# Check 7: DCSS 0.35.0 CC0 32x32 Tileset & 100% Coverage
# --------------------------------------------------------------------------- #

TILE_SIZE = 32
ATLAS_FILES = (
    (0, "atlas_dngn.png"),
    (1, "atlas_mon.png"),
    (2, "atlas_item.png"),
    (3, "atlas_player.png"),
    (4, "atlas_misc.png"),
    (5, "atlas_custom.png"),
)
CANONICAL_MISC_KEYS = (
    "misc/sleeping", "misc/unaware", "misc/fleeing", "misc/confused",
    "misc/blind", "misc/hasted", "misc/slowed", "misc/friendly",
    "misc/summoned", "misc/poison", "misc/stunned", "misc/cursor",
    "misc/cursor_red", "misc/cursor_green", "misc/stack_plus",
    "misc/invis_ghost", "misc/water_mask", "misc/lava_mask",
    "misc/fx_bolt", "misc/fx_fire", "misc/fx_cold", "misc/fx_elec",
    "misc/fx_poison", "misc/fx_magic",
)
CANONICAL_PLAYER_KEYS = (
    "player/armor_robe", "player/armor_leather", "player/armor_chain",
    "player/armor_plate", "player/armor_dragon", "player/cloak_basic",
    "player/cloak_magic", "player/helm_cap", "player/helm_iron",
    "player/helm_crown", "player/weapon_sword", "player/weapon_axe",
    "player/weapon_polearm", "player/weapon_mace", "player/weapon_staff",
    "player/weapon_bow", "player/shield_buckler", "player/shield_kite",
    "player/shield_tower", "player/boots_basic",
)
HEX_TINT_RE = re.compile(r"^[0-9A-Fa-f]{6}$")


def read_png_ihdr(path):
    """Return (width, height, bit_depth, color_type) or raise ValueError."""
    with open(path, "rb") as f:
        hdr = f.read(29)
    if len(hdr) < 29 or hdr[:8] != b"\x89PNG\r\n\x1a\n" or hdr[12:16] != b"IHDR":
        raise ValueError("not a valid PNG file")
    w, h, bit_depth, color_type = struct.unpack(">IIBB", hdr[16:26])
    return w, h, bit_depth, color_type


def check_dcss32_tiles(repo, data):
    c = Check(7, "DCSS 0.35.0 CC0 tileset & 100% coverage")
    base = ("lib", "xtra", "dcss32")

    # 1. Verify PNG atlases, manifest.json, LICENSE-CC0.txt, tiles_index.txt
    atlas_dims = {}                     # atlas_id -> (cols, rows)
    total_bytes = 0
    for aid, fn in ATLAS_FILES:
        rel = base + (fn,)
        if not repo.exists(*rel):
            c.fail("%s is missing" % "/".join(rel))
            continue
        p = repo.path(*rel)
        total_bytes += os.path.getsize(p)
        try:
            w, h, bd, ct = read_png_ihdr(p)
        except (OSError, ValueError) as e:
            c.fail("%s: %s" % ("/".join(rel), e))
            continue
        if w == 0 or h == 0 or (w % TILE_SIZE) != 0 or (h % TILE_SIZE) != 0:
            c.fail("%s: dimensions %dx%d not positive multiples of %d" % ("/".join(rel), w, h, TILE_SIZE))
        if bd != 8 or ct != 6:
            c.fail("%s: expected 8-bit RGBA (color_type=6), got bit_depth=%d color_type=%d" % ("/".join(rel), bd, ct))
        atlas_dims[aid] = (w // TILE_SIZE, h // TILE_SIZE)

    for fn in ("manifest.json", "LICENSE-CC0.txt", "tiles_index.txt"):
        rel = base + (fn,)
        if not repo.exists(*rel):
            c.fail("%s is missing" % "/".join(rel))

    if repo.exists(*(base + ("manifest.json",))):
        try:
            with open(repo.path(*(base + ("manifest.json",))), encoding="utf-8") as f:
                manifest = json.load(f)
            if not isinstance(manifest, dict):
                c.fail("lib/xtra/dcss32/manifest.json: top-level JSON must be an object")
        except (OSError, ValueError) as e:
            c.fail("lib/xtra/dcss32/manifest.json: invalid JSON (%s)" % e)

    # 2. Parse tiles_index.txt and validate every (atlas_id, col, row) is strictly in bounds
    index = {}                          # key -> (atlas_id, col, row)
    if repo.exists(*(base + ("tiles_index.txt",))):
        for no, l in data_lines(repo.lines(*(base + ("tiles_index.txt",)))):
            parts = l.split()
            if len(parts) != 4:
                c.fail("lib/xtra/dcss32/tiles_index.txt:%d: expected '<key> <atlas_id> <col> <row>', got %r" % (no, l))
                continue
            key, aid, col, row = parts[0], to_int(parts[1]), to_int(parts[2]), to_int(parts[3])
            if aid is None or col is None or row is None:
                c.fail("lib/xtra/dcss32/tiles_index.txt:%d: non-integer coordinates in %r" % (no, l))
                continue
            if key in index:
                c.fail("lib/xtra/dcss32/tiles_index.txt:%d: duplicate tile key %r" % (no, key))
                continue
            if aid not in atlas_dims:
                c.fail("lib/xtra/dcss32/tiles_index.txt:%d: unknown or missing atlas_id %d for %r" % (no, aid, key))
                continue
            max_c, max_r = atlas_dims[aid]
            if not (0 <= col < max_c and 0 <= row < max_r):
                c.fail("lib/xtra/dcss32/tiles_index.txt:%d: %r (%d,%d) out of bounds for atlas %d (%dx%d)"
                       % (no, key, col, row, aid, max_c, max_r))
                continue
            index[key] = (aid, col, row)

        for req in CANONICAL_MISC_KEYS:
            if req not in index:
                c.fail("lib/xtra/dcss32/tiles_index.txt: missing canonical misc key %r" % req)
            elif index[req][0] != 4:
                c.fail("lib/xtra/dcss32/tiles_index.txt: canonical key %r must be in atlas 4, found atlas %d" % (req, index[req][0]))
        for req in CANONICAL_PLAYER_KEYS:
            if req not in index:
                c.fail("lib/xtra/dcss32/tiles_index.txt: missing canonical player overlay key %r" % req)
            elif index[req][0] != 3:
                c.fail("lib/xtra/dcss32/tiles_index.txt: canonical key %r must be in atlas 3, found atlas %d" % (req, index[req][0]))

    # 3. Parse lib/pref/tiles-dcss32.prf and assert 0 broken keys & 100% coverage
    prf = ("lib", "pref", "tiles-dcss32.prf")
    if not repo.exists(*prf):
        c.fail("lib/pref/tiles-dcss32.prf is missing")
        return c

    f_map, k_map, a_map, r_map, p_map, b_map = {}, {}, {}, {}, {}, {}
    for no, l in data_lines(repo.lines(*prf)):
        parts = l.split(":")
        tag = parts[0]
        if tag == "F" and len(parts) == 4:
            fid, key, tint = to_int(parts[1]), parts[2], parts[3]
            if fid is None:
                c.fail("tiles-dcss32.prf:%d: invalid F: id %r" % (no, parts[1]))
            elif fid in f_map:
                c.fail("tiles-dcss32.prf:%d: duplicate F:%d" % (no, fid))
            else:
                f_map[fid] = key
            if key not in index:
                c.fail("tiles-dcss32.prf:%d: F:%s references unknown tile key %r" % (no, parts[1], key))
            if not HEX_TINT_RE.match(tint):
                c.fail("tiles-dcss32.prf:%d: invalid tint hex %r" % (no, tint))
        elif tag == "K" and len(parts) == 5:
            tv, sv, key, tint = to_int(parts[1]), to_int(parts[2]), parts[3], parts[4]
            if tv is None or sv is None:
                c.fail("tiles-dcss32.prf:%d: invalid K: tval/sval %r" % (no, l))
            elif (tv, sv) in k_map:
                c.fail("tiles-dcss32.prf:%d: duplicate K:%d:%d" % (no, tv, sv))
            else:
                k_map[(tv, sv)] = key
            if key not in index:
                c.fail("tiles-dcss32.prf:%d: K:%s:%s references unknown tile key %r" % (no, parts[1], parts[2], key))
            if not HEX_TINT_RE.match(tint):
                c.fail("tiles-dcss32.prf:%d: invalid tint hex %r" % (no, tint))
        elif tag == "A" and len(parts) == 4:
            aid_v, key, tint = to_int(parts[1]), parts[2], parts[3]
            if aid_v is None or aid_v not in data.a:
                c.fail("tiles-dcss32.prf:%d: invalid or unknown A: artifact id %r" % (no, parts[1]))
            elif aid_v in a_map:
                c.fail("tiles-dcss32.prf:%d: duplicate A:%d" % (no, aid_v))
            else:
                a_map[aid_v] = key
            if key not in index:
                c.fail("tiles-dcss32.prf:%d: A:%s references unknown tile key %r" % (no, parts[1], key))
            if not HEX_TINT_RE.match(tint):
                c.fail("tiles-dcss32.prf:%d: invalid tint hex %r" % (no, tint))
        elif tag == "R" and len(parts) == 4:
            rid, key, tint = to_int(parts[1]), parts[2], parts[3]
            if rid is None:
                c.fail("tiles-dcss32.prf:%d: invalid R: id %r" % (no, parts[1]))
            elif rid in r_map:
                c.fail("tiles-dcss32.prf:%d: duplicate R:%d" % (no, rid))
            else:
                r_map[rid] = key
            if key not in index:
                c.fail("tiles-dcss32.prf:%d: R:%s references unknown tile key %r" % (no, parts[1], key))
            if not HEX_TINT_RE.match(tint):
                c.fail("tiles-dcss32.prf:%d: invalid tint hex %r" % (no, tint))
        elif tag == "P" and len(parts) == 4:
            pid, key, tint = to_int(parts[1]), parts[2], parts[3]
            if pid is None:
                c.fail("tiles-dcss32.prf:%d: invalid P: id %r" % (no, parts[1]))
            elif pid in p_map:
                c.fail("tiles-dcss32.prf:%d: duplicate P:%d" % (no, pid))
            else:
                p_map[pid] = key
            if key not in index:
                c.fail("tiles-dcss32.prf:%d: P:%s references unknown tile key %r" % (no, parts[1], key))
            if not HEX_TINT_RE.match(tint):
                c.fail("tiles-dcss32.prf:%d: invalid tint hex %r" % (no, tint))
        elif tag == "B" and len(parts) == 6:
            did, fk, wk, ft, wt = to_int(parts[1]), parts[2], parts[3], parts[4], parts[5]
            if did is None:
                c.fail("tiles-dcss32.prf:%d: invalid B: id %r" % (no, parts[1]))
            elif did in b_map:
                c.fail("tiles-dcss32.prf:%d: duplicate B:%d" % (no, did))
            else:
                b_map[did] = (fk, wk)
            if fk not in index:
                c.fail("tiles-dcss32.prf:%d: B:%s references unknown floor key %r" % (no, parts[1], fk))
            if wk not in index:
                c.fail("tiles-dcss32.prf:%d: B:%s references unknown wall key %r" % (no, parts[1], wk))
            if not HEX_TINT_RE.match(ft) or not HEX_TINT_RE.match(wt):
                c.fail("tiles-dcss32.prf:%d: invalid branch tint hex (%r, %r)" % (no, ft, wt))
        else:
            c.fail("tiles-dcss32.prf:%d: unrecognized or malformed line %r" % (no, l))

    # 100% coverage assertions
    real_r = {rid for rid in data.r if rid >= 1}
    real_k = set(data.k_by_ts)
    real_f = set(data.f)
    real_d = {did for did in data.d if did >= 1}
    real_p = set(range(74))

    miss_r = sorted(real_r - set(r_map))
    miss_k = sorted(real_k - set(k_map))
    miss_f = sorted(real_f - set(f_map))
    miss_p = sorted(real_p - set(p_map))
    miss_d = sorted(real_d - set(b_map))

    if miss_r:
        c.fail("tiles-dcss32.prf: %d unmapped monsters (e.g. %s)" % (len(miss_r), miss_r[:5]))
    if miss_k:
        c.fail("tiles-dcss32.prf: %d unmapped object kinds (e.g. %s)" % (len(miss_k), miss_k[:5]))
    if miss_f:
        c.fail("tiles-dcss32.prf: %d unmapped terrain features (e.g. %s)" % (len(miss_f), miss_f[:5]))
    if miss_p:
        c.fail("tiles-dcss32.prf: %d unmapped player races (e.g. %s)" % (len(miss_p), miss_p[:5]))
    if miss_d:
        c.fail("tiles-dcss32.prf: %d unmapped dungeons in B: (e.g. %s)" % (len(miss_d), miss_d[:5]))

    # v1.1.0 Visual Polish & Anti-Regression Guards
    for set_art_id in range(398, 411):
        if set_art_id not in a_map:
            c.fail("tiles-dcss32.prf: M4 Artifact Set piece A:%d missing override" % set_art_id)
    for bad_mon_race in (38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 52, 53, 54, 55, 56, 57, 58, 59, 61, 62, 66, 68, 71, 73):
        if p_map.get(bad_mon_race) == "player/race_human":
            c.fail("tiles-dcss32.prf: Monster Race P:%d regressed to player/race_human" % bad_mon_race)
    for pid, pkey in p_map.items():
        if pkey == "player/race_shadow":
            c.fail("tiles-dcss32.prf: Race P:%d regressed to invisible floor shadow player/race_shadow" % pid)
    for (tv, sv), kkey in k_map.items():
        if tv != 40 and kkey == "item/amulet_amethyst":
            c.fail("tiles-dcss32.prf: Non-amulet K:%d:%d regressed to item/amulet_amethyst" % (tv, sv))
    for rid, rkey in r_map.items():
        if rkey.startswith(("mon/panlord_demon_head_", "mon/panlord_demon_body_", "mon/panlord_demon_wings_", "mon/nonliving_mannequin_", "mon/statues_overlay_")):
            c.fail("tiles-dcss32.prf: Monster R:%d mapped to excluded composable/mannequin tile %r" % (rid, rkey))
    if f_map.get(16) == "dngn/door_closed":
        c.fail("tiles-dcss32.prf: F:16 TRAP_TRAPDOOR regressed to dngn/door_closed")
    if f_map.get(2) == "dngn/trap_generic":
        c.fail("tiles-dcss32.prf: F:2 INVIS regressed to visible dngn/trap_generic")

    # v1.1.1 Guard: forbid DCSS *_i_* corner inventory overlay badges in PRF & catalog JSON
    for tag_lbl, mapping in (("F", f_map), ("K", k_map), ("A", a_map), ("R", r_map), ("P", p_map)):
        for k_id, tkey in mapping.items():
            if "_i_" in tkey:
                c.fail("tiles-dcss32.prf: %s:%s uses DCSS inventory overlay badge %r" % (tag_lbl, k_id, tkey))
    for did, (fk, wk) in b_map.items():
        if "_i_" in fk or "_i_" in wk:
            c.fail("tiles-dcss32.prf: B:%d uses DCSS inventory overlay badge (%r, %r)" % (did, fk, wk))

    # Cross-check site/data/*.json sprites against *_i_* overlays
    overlay_coords = {coords: key for key, coords in index.items() if "_i_" in key}
    catalog_checks = (
        (("site", "data", "builds.json"), ("classes", "races")),
        (("site", "data", "egos.json"), None),
        (("site", "data", "items.json"), None),
        (("site", "data", "weapons.json"), None),
        (("site", "data", "armor.json"), None),
        (("site", "data", "artifacts.json"), ("items",)),
        (("site", "data", "monsters.json"), None),
        (("site", "data", "sprints.json"), None),
    )
    for rel_json, list_keys in catalog_checks:
        if not repo.exists(*rel_json):
            continue
        try:
            with open(repo.path(*rel_json), encoding="utf-8") as jf:
                jdata = json.load(jf)
        except (OSError, ValueError) as e:
            c.fail("%s: invalid JSON (%s)" % ("/".join(rel_json), e))
            continue
        buckets = (
            [(lk, jdata.get(lk, [])) for lk in list_keys]
            if isinstance(jdata, dict) and list_keys
            else [("entries", jdata if isinstance(jdata, list) else [])]
        )
        for lk, rows in buckets:
            for item in rows:
                if not isinstance(item, dict):
                    continue
                sp = item.get("sprite")
                if not isinstance(sp, dict):
                    continue
                coord = (sp.get("a"), sp.get("c"), sp.get("r"))
                if coord in overlay_coords:
                    c.fail("%s: %s %r uses DCSS inventory overlay badge %r"
                           % ("/".join(rel_json), lk, item.get("name", item.get("id")), overlay_coords[coord]))

    c.stat("atlases=%d (%.1f KB)  indexed_tiles=%d  A:%d  R:%d/%d  K:%d/%d  F:%d/%d  P:%d/%d  B:%d/%d"
           % (len(atlas_dims), total_bytes / 1024.0, len(index), len(a_map),
              len(real_r) - len(miss_r), len(real_r),
              len(real_k) - len(miss_k), len(real_k),
              len(real_f) - len(miss_f), len(real_f),
              len(real_p) - len(miss_p), len(real_p),
              len(real_d) - len(miss_d), len(real_d)))
    return c


# --------------------------------------------------------------------------- #
# Check 8: Sprints & Micro-Games (lib/edit/sprints/*.txt)
# --------------------------------------------------------------------------- #

SPRINT_SLUG_RE = re.compile(r"^[a-z0-9_-]{1,24}$")
SPRINT_REQUIRED_KEYS = (
    "ID", "NAME", "CATEGORY", "TAGLINE", "DURATION", "DIFFICULTY", "MODE",
    "XP_MULT", "GOLD_MULT", "START_LEVEL", "START_GOLD", "BASE_DEPTH",
    "SHOP_TIER", "ALLOW_RECALL", "ALLOW_TELEPORT_LEVEL", "RACE_FILTER",
    "DRAFT_MODE", "MUTAGEN_SHRINE", "ALLOW_ENDLESS", "VAULT_SEAL",
    "WIN_CONDITION",
)


def check_sprints(repo, data, resolver):
    c = Check(8, "Sprints & Micro-Games (lib/edit/sprints/)")
    sdir = repo.path("lib", "edit", "sprints")
    idx_rel = ("lib", "edit", "sprints", "index.txt")
    if not repo.exists(*idx_rel):
        c.fail("lib/edit/sprints/index.txt is missing")
        return c

    # Pure ASCII check on index.txt
    idx_raw = open(repo.path(*idx_rel), "rb").read()
    if any(b > 127 for b in idx_raw):
        c.fail("lib/edit/sprints/index.txt contains non-ASCII bytes")

    slugs = []
    seen_slugs = set()
    for no, l in data_lines(repo.lines(*idx_rel)):
        sl = l.strip()
        if not SPRINT_SLUG_RE.match(sl):
            c.fail("lib/edit/sprints/index.txt:%d: invalid sprint slug %r" % (no, sl))
            continue
        if sl in seen_slugs:
            c.fail("lib/edit/sprints/index.txt:%d: duplicate sprint slug %r" % (no, sl))
            continue
        seen_slugs.add(sl)
        slugs.append(sl)

    if not slugs:
        c.fail("lib/edit/sprints/index.txt lists 0 sprints")
        return c

    disk_txts = sorted(
        fn[:-4] for fn in os.listdir(sdir)
        if fn.endswith(".txt") and fn != "index.txt"
    )
    for extra in sorted(set(disk_txts) - seen_slugs):
        c.warn("lib/edit/sprints/%s.txt is not listed in index.txt" % extra)

    feat_names = {f["name"] for f in data.f.values() if f.get("name")}
    total_maps = 0
    total_waves = 0
    total_floors = 0
    total_stages = 0

    for sl in slugs:
        rel = ("lib", "edit", "sprints", sl + ".txt")
        where_file = "lib/edit/sprints/%s.txt" % sl
        if not repo.exists(*rel):
            c.fail("%s is missing (listed in index.txt)" % where_file)
            continue
        raw = open(repo.path(*rel), "rb").read()
        if any(b > 127 for b in raw):
            c.fail("%s contains non-ASCII bytes" % where_file)

        hdr = {}
        waves = []
        floors = []
        stages = []
        wing_guardians = []
        blocks = []          # list of (stage_num, T_line, L_defs, M_rows)
        cur_t = None
        cur_l = {}
        cur_m = []
        cur_stage = 0

        def flush_block():
            nonlocal cur_t, cur_l, cur_m
            if cur_t is not None or cur_m:
                blocks.append((cur_stage, cur_t, cur_l, cur_m))
            cur_t = None
            cur_l = {}
            cur_m = []

        for no, l in data_lines(repo.lines(*rel)):
            if l.startswith("S:"):
                parts = l.split(":")
                key = parts[1] if len(parts) > 1 else ""
                val = ":".join(parts[2:]) if len(parts) > 2 else ""
                if key == "DESC":
                    continue
                elif key in ("STARTER_ITEM", "STAGE_ITEM"):
                    if len(parts) != 6:
                        c.fail("%s:%d: %s expects 4 colon-separated ints (tval:sval:qty:ego)" % (where_file, no, key))
                        continue
                    tv, sv, qty, ego = [to_int(x) for x in parts[2:6]]
                    if None in (tv, sv, qty, ego):
                        c.fail("%s:%d: %s has non-integer field in %r" % (where_file, no, key, l))
                    else:
                        if (tv, sv) not in data.k_by_ts:
                            c.fail("%s:%d: %s unknown object kind (%d, %d)" % (where_file, no, key, tv, sv))
                        if qty < 1:
                            c.fail("%s:%d: %s qty must be >= 1" % (where_file, no, key))
                        if ego != 0 and ego not in data.e:
                            c.fail("%s:%d: %s unknown ego id %d" % (where_file, no, key, ego))
                elif key == "WAVE":
                    if len(parts) < 6:
                        c.fail("%s:%d: S:WAVE expects num:depth:title:r_idx_csv" % (where_file, no))
                        continue
                    wnum, wdep = to_int(parts[2]), to_int(parts[3])
                    wtitle = parts[4]
                    wmons = [x.strip() for x in parts[5].split(",") if x.strip()]
                    if wnum is None or wdep is None or not wtitle or not wmons:
                        c.fail("%s:%d: malformed S:WAVE line %r" % (where_file, no, l))
                        continue
                    for ms in wmons:
                        rid = to_int(ms)
                        if rid is None or rid not in data.r or rid == 0:
                            c.fail("%s:%d: S:WAVE:%d unknown monster id %r" % (where_file, no, wnum, ms))
                    waves.append((wnum, wdep, wtitle, wmons))
                elif key == "FLOOR":
                    if len(parts) < 6:
                        c.fail("%s:%d: S:FLOOR expects num:depth:boss_r_idx:title" % (where_file, no))
                        continue
                    fnum, fdep, fboss = to_int(parts[2]), to_int(parts[3]), to_int(parts[4])
                    if None in (fnum, fdep, fboss):
                        c.fail("%s:%d: malformed S:FLOOR line %r" % (where_file, no, l))
                        continue
                    if fboss != 0 and (fboss not in data.r):
                        c.fail("%s:%d: S:FLOOR:%d unknown boss monster id %d" % (where_file, no, fnum, fboss))
                    floors.append((fnum, fdep, fboss))
                elif key == "STAGE":
                    flush_block()
                    if len(parts) < 5:
                        c.fail("%s:%d: S:STAGE expects num:depth:title" % (where_file, no))
                        continue
                    snum, sdep = to_int(parts[2]), to_int(parts[3])
                    if snum is None or sdep is None:
                        c.fail("%s:%d: malformed S:STAGE line %r" % (where_file, no, l))
                        continue
                    cur_stage = snum
                    stages.append((snum, sdep))
                elif key == "WING_GUARDIAN":
                    rid = to_int(val)
                    if rid is None or rid not in data.r or rid == 0:
                        c.fail("%s:%d: S:WING_GUARDIAN unknown monster id %r" % (where_file, no, val))
                    else:
                        wing_guardians.append(rid)
                else:
                    hdr[key] = val
            elif l.startswith("T:"):
                if cur_m:
                    flush_block()
                cur_t = (no, l)
            elif l.startswith("L:") and len(l) >= 4 and l[3] == ":":
                glyph = l[2]
                spec = l[4:]
                cur_l[glyph] = (no, spec)
                # Validate L: components (feature, MON, ART, EGO)
                for seg in spec.split(":"):
                    seg = seg.strip()
                    if not seg:
                        continue
                    if seg.startswith("MON(") and seg.endswith(")"):
                        inner = seg[4:-1]
                        margs = [a.strip() for a in inner.split(",")]
                        if not (1 <= len(margs) <= 2):
                            c.fail("%s:%d: MON() must have 1 or 2 comma-separated args: %r" % (where_file, no, seg))
                        elif resolver.monster(margs[0]) is None:
                            c.fail("%s:%d: unknown MON(%s)" % (where_file, no, margs[0]))
                    elif seg.startswith("ART(") and seg.endswith(")"):
                        arg = seg[4:-1].strip()
                        if arg != "*" and resolver.artifact(arg) is None:
                            c.fail("%s:%d: unknown ART(%s)" % (where_file, no, arg))
                    elif seg.startswith("EGO(") and seg.endswith(")"):
                        arg = seg[4:-1].strip()
                        if arg.isdigit() and int(arg) not in data.e:
                            c.fail("%s:%d: unknown EGO(%s)" % (where_file, no, arg))
                    elif seg.startswith(("OBJ(", "TRAP(", "SECRET(")):
                        pass
                    else:
                        fname = seg.split("(", 1)[0].strip()
                        if fname not in feat_names:
                            c.fail("%s:%d: unknown terrain feature %r in %r" % (where_file, no, fname, l))
            elif l.startswith("M:"):
                cur_m.append((no, l[2:]))
        flush_block()

        # Header checks
        for rk in SPRINT_REQUIRED_KEYS:
            if rk not in hdr or not hdr[rk]:
                c.fail("%s: missing required S:%s header" % (where_file, rk))
        if hdr.get("ID") and hdr["ID"] != sl:
            c.fail("%s: S:ID:%s does not match slug %r" % (where_file, hdr["ID"], sl))
        mode = hdr.get("MODE", "")
        if mode not in ("MAP", "WAVES", "TOWER", "STAGES"):
            c.fail("%s: invalid S:MODE:%r" % (where_file, mode))
        if hdr.get("CATEGORY") not in ("Sprint", "Micro-Game"):
            c.fail("%s: invalid S:CATEGORY:%r" % (where_file, hdr.get("CATEGORY")))
        if hdr.get("DIFFICULTY") not in ("Starter", "Standard", "Hard", "Exotic"):
            c.fail("%s: invalid S:DIFFICULTY:%r" % (where_file, hdr.get("DIFFICULTY")))
        if hdr.get("RACE_FILTER") not in ("ALL", "MONSTER_ONLY", "STANDARD_ONLY"):
            c.fail("%s: invalid S:RACE_FILTER:%r" % (where_file, hdr.get("RACE_FILTER")))

        for ikey, lo, hi in (
            ("XP_MULT", 100, 5000), ("GOLD_MULT", 100, 5000),
            ("START_LEVEL", 1, 50), ("START_GOLD", 0, 100000),
            ("BASE_DEPTH", 1, 100), ("SHOP_TIER", 0, 5),
            ("ALLOW_RECALL", 0, 1), ("ALLOW_TELEPORT_LEVEL", 0, 1),
            ("DRAFT_MODE", 0, 1), ("MUTAGEN_SHRINE", 0, 1),
            ("ALLOW_ENDLESS", 0, 1), ("VAULT_SEAL", 0, 1),
        ):
            v = to_int(hdr.get(ikey, ""))
            if v is None or not (lo <= v <= hi):
                c.fail("%s: S:%s=%r out of range [%d..%d]" % (where_file, ikey, hdr.get(ikey), lo, hi))

        # Win condition check
        wc = hdr.get("WIN_CONDITION", "")
        wparts = wc.split(":")
        if len(wparts) != 2 or wparts[0] not in ("KILL_BOSS", "CLEAR_WAVES", "CLEAR_STAGES"):
            c.fail("%s: invalid S:WIN_CONDITION:%r" % (where_file, wc))
        else:
            wkind, wval = wparts[0], to_int(wparts[1])
            if wval is None or wval <= 0:
                c.fail("%s: invalid numeric arg in S:WIN_CONDITION:%r" % (where_file, wc))
            elif wkind == "KILL_BOSS" and wval not in data.r:
                c.fail("%s: S:WIN_CONDITION boss monster %d not in r_info.txt" % (where_file, wval))
            elif wkind == "CLEAR_WAVES" and len(waves) != wval:
                c.fail("%s: WIN_CONDITION CLEAR_WAVES:%d but found %d S:WAVE lines" % (where_file, wval, len(waves)))
            elif wkind == "CLEAR_STAGES" and len(stages) != wval:
                c.fail("%s: WIN_CONDITION CLEAR_STAGES:%d but found %d S:STAGE blocks" % (where_file, wval, len(stages)))

        if hdr.get("VAULT_SEAL") == "1" and not wing_guardians:
            c.fail("%s: S:VAULT_SEAL:1 requires at least one S:WING_GUARDIAN" % where_file)
        if mode == "TOWER" and not floors:
            c.fail("%s: S:MODE:TOWER requires S:FLOOR definitions" % where_file)
        if mode == "STAGES" and len(blocks) != len(stages):
            c.fail("%s: S:MODE:STAGES has %d S:STAGE headers vs %d map blocks" % (where_file, len(stages), len(blocks)))
        if not blocks:
            c.fail("%s: no T:/L:/M: map blocks found" % where_file)

        # Map block validation
        for st_num, t_info, l_defs, m_rows in blocks:
            total_maps += 1
            if t_info is None or t_info[1] != "T:QUEST:NORMAL:NO_ROTATE":
                c.fail("%s (stage %d): map block must start with T:QUEST:NORMAL:NO_ROTATE" % (where_file, st_num))
            if not m_rows:
                c.fail("%s (stage %d): empty M: map block" % (where_file, st_num))
                continue
            h = len(m_rows)
            widths = {len(r) for _, r in m_rows}
            w = max(widths)
            if len(widths) != 1:
                c.fail("%s (stage %d): non-rectangular M: rows (widths=%s)" % (where_file, st_num, sorted(widths)))
            if h > 66 or w > 198:
                c.fail("%s (stage %d): map %dx%d exceeds CrawlBand 66x198 limit" % (where_file, st_num, h, w))
            used = set("".join(r for _, r in m_rows))
            if "@" not in used:
                c.fail("%s (stage %d): map is missing '@' player start" % (where_file, st_num))
            undef = sorted(used - set(l_defs))
            if undef:
                c.fail("%s (stage %d): map uses undefined legend glyphs %r" % (where_file, st_num, undef))

        total_waves += len(waves)
        total_floors += len(floors)
        total_stages += len(stages)

    c.stat("sprints=%d  maps=%d  waves=%d  tower_floors=%d  stages=%d"
           % (len(slugs), total_maps, total_waves, total_floors, total_stages))
    return c


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #

def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate CrawlBand/FrogComposband lib/ data files.")
    ap.add_argument("--root", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."),
                    help="repository root (default: parent of scripts/)")
    ap.add_argument("-v", "--verbose", action="store_true", help="print every finding, not just the first %d per check" % 8)
    ap.add_argument("-q", "--quiet", action="store_true", help="print only the summary table")
    args = ap.parse_args(argv)

    repo = Repo(args.root)
    for needed in ("lib/edit/r_info.txt", "lib/edit/misc.txt", "src/init1.c"):
        if not os.path.exists(repo.path(*needed.split("/"))):
            print("error: %s not found under %s (run from the repository root or pass --root)" % (needed, repo.root),
                  file=sys.stderr)
            return 2

    data = Data(repo)
    resolver = Resolver(data)
    checks = [
        check_misc(repo, data),
        check_d_info(repo, data),
        check_quests(repo, data, resolver),
        check_mon_files(repo, data),
        check_pref(repo, data),
        check_crawlband_invariants(repo, data),
        check_dcss32_tiles(repo, data),
        check_sprints(repo, data, resolver),
    ]

    limit = None if args.verbose else 8
    if not args.quiet:
        for c in checks:
            print("== Check %d: %s [%s]" % (c.number, c.title, c.status))
            for s in c.stats:
                print("   . " + s)
            shown = {FAIL: 0, WARN: 0, INFO: 0}
            for level in (FAIL, WARN, INFO):
                if level == INFO and not args.verbose:
                    continue
                items = [m for lv, m in c.findings if lv == level]
                for m in (items if limit is None else items[:limit]):
                    print("   %-4s %s" % (level, m))
                    shown[level] += 1
                if limit is not None and len(items) > limit:
                    print("   ...  (+%d more %s; rerun with -v)" % (len(items) - limit, level))
            print()

    width = max(len(c.title) for c in checks)
    print("Summary")
    print("-------")
    print("%-3s %-*s  %-6s %5s %5s %5s" % ("#", width, "Check", "Result", "FAIL", "WARN", "INFO"))
    for c in checks:
        print("%-3d %-*s  %-6s %5d %5d %5d" % (c.number, width, c.title, c.status, c.count(FAIL), c.count(WARN), c.count(INFO)))
    fails = sum(c.count(FAIL) for c in checks)
    warns = sum(c.count(WARN) for c in checks)
    print("-------")
    print("%d hard error(s), %d warning(s) -> %s" % (fails, warns, "FAILED" if fails else "OK"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
