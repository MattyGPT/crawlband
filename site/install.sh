#!/bin/sh
# CrawlBand Seamless Linux / Omarchy Installer & Updater (no sudo required)
# Usage: curl -fsSL https://crawlband.org/install.sh | sh

set -eu

REPO="MattyGPT/crawlband"
API_URL="https://api.github.com/repos/${REPO}/releases/latest"

PREFIX="${XDG_DATA_HOME:-$HOME/.local/share}"
BIN_DIR="$HOME/.local/bin"
APP_DIR="${PREFIX}/crawlband"
LIB_DIR="${APP_DIR}/lib"
DESKTOP_DIR="${PREFIX}/applications"
ICON_DIR="${PREFIX}/icons/hicolor/scalable/apps"

need_cmd() {
    if ! command -v "$1" >/dev/null 2>&1; then
        printf 'Error: required command not found: %s\n' "$1" >&2
        exit 1
    fi
}

need_cmd curl
need_cmd tar

OS="$(uname -s)"
ARCH="$(uname -m)"
if [ "$OS" != "Linux" ] || [ "$ARCH" != "x86_64" ]; then
    printf 'CrawlBand install.sh currently supports Linux x86_64 (detected %s %s).\n' "$OS" "$ARCH" >&2
    printf 'Download macOS / Windows bundles or build from source at:\n' >&2
    printf '  https://github.com/%s/releases/latest\n' "$REPO" >&2
    exit 1
fi

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/crawlband-install.XXXXXX")"
cleanup() {
    rm -rf "$TMP_DIR"
}
trap cleanup EXIT INT TERM

printf '==> Checking latest CrawlBand release...\n'
REL_JSON="$TMP_DIR/release.json"
curl -fsSL -H "Accept: application/vnd.github+json" "$API_URL" -o "$REL_JSON"

TAR_URL="$(grep -o 'https://[^"]*linux-x86_64\.tar\.gz' "$REL_JSON" | head -n 1 || true)"
if [ -z "$TAR_URL" ]; then
    printf 'Error: could not locate Linux x86_64 release tarball in GitHub Releases.\n' >&2
    exit 1
fi

printf '==> Downloading %s\n' "$TAR_URL"
curl -fsSL "$TAR_URL" -o "$TMP_DIR/crawlband.tar.gz"

printf '==> Extracting...\n'
tar -xzf "$TMP_DIR/crawlband.tar.gz" -C "$TMP_DIR"

SRC_DIR="$(find "$TMP_DIR" -mindepth 1 -maxdepth 1 -type d -name 'crawlband-*' | head -n 1 || true)"
if [ -z "$SRC_DIR" ] || [ ! -x "$SRC_DIR/crawlband" ] || [ ! -d "$SRC_DIR/lib" ]; then
    printf 'Error: unexpected archive layout in downloaded tarball.\n' >&2
    exit 1
fi

printf '==> Installing into %s and %s (preserving existing saves)...\n' "$BIN_DIR" "$APP_DIR"
mkdir -p "$BIN_DIR" "$LIB_DIR" "$DESKTOP_DIR" "$ICON_DIR"

# Install binary atomically
cp -f "$SRC_DIR/crawlband" "$BIN_DIR/crawlband.new"
chmod 755 "$BIN_DIR/crawlband.new"
mv -f "$BIN_DIR/crawlband.new" "$BIN_DIR/crawlband"

# Update game data directories without overwriting user saves, scores, or layout prefs
for sub in edit file help info pref xtra script; do
    if [ -d "$SRC_DIR/lib/$sub" ]; then
        rm -rf "${LIB_DIR:?}/$sub"
        cp -R "$SRC_DIR/lib/$sub" "$LIB_DIR/$sub"
    fi
done
for udir in save user apex bone data; do
    mkdir -p "$LIB_DIR/$udir"
done

# Install XDG desktop entry (pointing directly to installed binary for Super+Space launchers)
if [ -f "$SRC_DIR/share/crawlband.desktop" ]; then
    sed "s|^Exec=.*|Exec=${BIN_DIR}/crawlband -msdl2|" "$SRC_DIR/share/crawlband.desktop" \
        > "$DESKTOP_DIR/crawlband.desktop"
else
    cat > "$DESKTOP_DIR/crawlband.desktop" << EOF
[Desktop Entry]
Type=Application
Name=CrawlBand
GenericName=Roguelike RPG
Comment=Modern desktop Angband variant with DCSS 0.35 ergonomics and 32x32 CC0 tiles
Exec=${BIN_DIR}/crawlband -msdl2
Icon=crawlband
Terminal=false
Categories=Game;RolePlaying;
StartupWMClass=crawlband
StartupNotify=true
EOF
fi

if [ -f "$SRC_DIR/share/crawlband.svg" ]; then
    cp -f "$SRC_DIR/share/crawlband.svg" "$ICON_DIR/crawlband.svg"
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f "${PREFIX}/icons/hicolor" >/dev/null 2>&1 || true
fi

printf '\nCrawlBand installed successfully!\n'
printf '  Launch from your app launcher (Omarchy: Super + Space -> CrawlBand)\n'
printf '  or run: %s -msdl2\n' "$BIN_DIR/crawlband"
printf '  Re-run this exact command anytime to update while keeping all saves.\n'

case ":${PATH:-}:" in
    *":${BIN_DIR}:"*) ;;
    *)
        printf '\nNote: %s is not in your PATH. Add this to your shell profile if you want to run "crawlband" directly:\n' "$BIN_DIR"
        printf '  export PATH="$HOME/.local/bin:$PATH"\n'
        ;;
esac
