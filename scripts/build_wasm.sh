#!/usr/bin/env bash
# CrawlBand WebAssembly Build Script (Milestone 6 -- https://crawlband.org/play)
#
# Builds site/wasm/crawlband.{js,wasm,data} using Emscripten (SDL2 + SDL2_ttf +
# libpng + ASYNCIFY + IDBFS) with a stripped read-only /lib/ preload bundle so
# every file stays well under Cloudflare Workers Static Assets' 25 MiB cap.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="${REPO_ROOT}/site/wasm"

# Activate local emsdk if emcc is not already on PATH
if ! command -v emcc >/dev/null 2>&1; then
    for candidate in \
        "${EMSDK:-}/emsdk_env.sh" \
        "$HOME/.local/share/emsdk/emsdk_env.sh" \
        "/opt/emsdk/emsdk_env.sh"; do
        if [ -f "$candidate" ]; then
            EMSDK_QUIET=1 source "$candidate"
            break
        fi
    done
fi

if ! command -v emcc >/dev/null 2>&1 || ! command -v emcmake >/dev/null 2>&1; then
    echo "Error: emcc / emcmake not found. Install emsdk (e.g. ~/.local/share/emsdk) first." >&2
    exit 1
fi

TMP_BASE="$(mktemp -d "${TMPDIR:-/tmp}/crawlband-wasm.XXXXXX")"
STAGE_LIB="${TMP_BASE}/lib"
BUILD_DIR="${TMP_BASE}/build"

cleanup() {
    rm -rf "${TMP_BASE}"
}
trap cleanup EXIT INT TERM

echo "==> Staging lean read-only /lib/ bundle for WASM preload..."
mkdir -p "${STAGE_LIB}/xtra/font"

for dir in edit file help info pref; do
    cp -a "${REPO_ROOT}/lib/${dir}" "${STAGE_LIB}/${dir}"
done
cp -a "${REPO_ROOT}/lib/xtra/dcss32" "${STAGE_LIB}/xtra/dcss32"
cp -f "${REPO_ROOT}/lib/xtra/font/LiberationMono-Regular.ttf" "${STAGE_LIB}/xtra/font/"
cp -f "${REPO_ROOT}/lib/xtra/font/LICENSE-FONT.txt" "${STAGE_LIB}/xtra/font/"

# Strip Makefiles, delete.me placeholders, source custom PNGs (already packed into atlas_custom.png), and generated html help
find "${STAGE_LIB}" -type f \( -name "Makefile" -o -name "delete.me" \) -delete
rm -rf "${STAGE_LIB}/help/html" "${STAGE_LIB}/help/text" "${STAGE_LIB}/xtra/dcss32/custom"

echo "==> Staged /lib/ size: $(du -sh "${STAGE_LIB}" | awk '{print $1}')"

echo "==> Configuring CMake with Emscripten ($(emcc --version | head -n 1))..."
GEN_ARGS=()
if command -v ninja >/dev/null 2>&1; then
    GEN_ARGS=(-G Ninja)
fi

emcmake cmake -S "${REPO_ROOT}" -B "${BUILD_DIR}" "${GEN_ARGS[@]}" \
    -DCMAKE_BUILD_TYPE=Release \
    -DENABLE_SDL2=ON \
    -DENABLE_GCU=OFF \
    -DENABLE_X11=OFF \
    -DENABLE_NO_INSTALL=ON \
    -DCRAWLBAND_WASM_LIB_DIR="${STAGE_LIB}"

echo "==> Building CrawlBand WASM..."
cmake --build "${BUILD_DIR}" --parallel

mkdir -p "${OUT_DIR}"
cp -f "${BUILD_DIR}/crawlband.js"   "${OUT_DIR}/crawlband.js"
cp -f "${BUILD_DIR}/crawlband.wasm" "${OUT_DIR}/crawlband.wasm"
cp -f "${BUILD_DIR}/crawlband.data" "${OUT_DIR}/crawlband.data"

echo "==> Checking Cloudflare 25 MiB per-file limit..."
MAX_BYTES=$((25 * 1024 * 1024))
for f in crawlband.js crawlband.wasm crawlband.data; do
    p="${OUT_DIR}/${f}"
    sz="$(wc -c < "${p}")"
    mib="$(awk "BEGIN { printf \"%.2f\", ${sz} / (1024*1024) }")"
    printf "  %-16s %10d bytes (%s MiB)\n" "${f}" "${sz}" "${mib}"
    if [ "${sz}" -ge "${MAX_BYTES}" ]; then
        echo "ERROR: ${f} exceeds Cloudflare 25 MiB static asset limit!" >&2
        exit 1
    fi
done

echo "==> CrawlBand WASM build complete in site/wasm/!"
