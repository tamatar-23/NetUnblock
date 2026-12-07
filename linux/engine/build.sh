#!/usr/bin/env bash
# Builds or extracts bin/nu-engine from bol-van/zapret (nfqws, MIT-licensed).
# Usage: linux/engine/build.sh <version> <output_bin_dir> [--from-source|--prebuilt]
set -euo pipefail

VER="${1:?version}"
OUT="${2:?output bin dir}"
MODE="${3:-auto}"

ZAPRET_VER="v72.13"
ZAPRET_URL="https://github.com/bol-van/zapret/releases/download/${ZAPRET_VER}/zapret-${ZAPRET_VER}.tar.gz"
ZAPRET_SHA256="25c74e6c5f48963fa244c2955e76694a07c39447245a0457e2efdc74b3317e68"

ARCH="$(uname -m)"
case "$ARCH" in
    x86_64|amd64)
        ZARCH="linux-x86_64"
        BIN_SHA256="f34615964d7321650197cd69d3f7cbfdaabe8118b5a0d57c6e41dccdff658999"
        ;;
    aarch64|arm64)
        ZARCH="linux-arm64"
        BIN_SHA256="75fc3d6352eb9ebf510dfa470797c5ea079c475755ae3c0a79b1e9aaaf0c37a6"
        ;;
    *)
        echo "Unsupported Linux architecture: $ARCH" >&2
        exit 1
        ;;
esac

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
VENDOR="$ROOT/vendor"
TARBALL="$VENDOR/zapret-${ZAPRET_VER}.tar.gz"

mkdir -p "$VENDOR" "$OUT"

if [[ -f "$TARBALL" ]]; then
    if ! echo "${ZAPRET_SHA256}  ${TARBALL}" | sha256sum -c - >/dev/null 2>&1; then
        rm -f "$TARBALL"
    fi
fi

if [[ ! -f "$TARBALL" ]]; then
    echo "Downloading zapret ${ZAPRET_VER}..."
    curl -fsSL --retry 3 -o "$TARBALL" "$ZAPRET_URL"
    echo "${ZAPRET_SHA256}  ${TARBALL}" | sha256sum -c -
fi

can_build_from_source() {
    command -v gcc >/dev/null 2>&1 || return 1
    command -v make >/dev/null 2>&1 || return 1
    printf '#include <libnetfilter_queue/libnetfilter_queue.h>\n#include <libnfnetlink/libnfnetlink.h>\n#include <libmnl/libmnl.h>\n#include <zlib.h>\nint main(void){return 0;}\n' \
        | gcc -x c - -fsyntax-only >/dev/null 2>&1
}

if [[ "$MODE" == "auto" ]]; then
    if can_build_from_source; then
        MODE="--from-source"
    else
        MODE="--prebuilt"
    fi
fi

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
tar -xzf "$TARBALL" -C "$WORK"
SRC="$WORK/zapret-${ZAPRET_VER}"

if [[ "$MODE" == "--from-source" ]]; then
    if ! can_build_from_source; then
        echo "Missing build dependencies for --from-source (need gcc, make, libnetfilter_queue-devel, libnfnetlink-devel, libmnl-devel, zlib-devel)." >&2
        exit 1
    fi
    echo "Building nu-engine (nfqws ${ZAPRET_VER}) from source..."
    make -C "$SRC/nfq" nfqws
    strip -s "$SRC/nfq/nfqws" 2>/dev/null || true
    cp "$SRC/nfq/nfqws" "$OUT/nu-engine"
elif [[ "$MODE" == "--prebuilt" ]]; then
    echo "Extracting verified zapret ${ZAPRET_VER} (${ZARCH}) nu-engine..."
    BIN="$SRC/binaries/${ZARCH}/nfqws"
    echo "${BIN_SHA256}  ${BIN}" | sha256sum -c -
    cp "$BIN" "$OUT/nu-engine"
else
    echo "Unknown mode: $MODE (expected --from-source or --prebuilt)" >&2
    exit 1
fi

chmod 0755 "$OUT/nu-engine"

LIC_DIR="$(cd "$OUT/.." && pwd)/licenses"
mkdir -p "$LIC_DIR"
if [[ -f "$SRC/docs/LICENSE.txt" ]]; then
    cp "$SRC/docs/LICENSE.txt" "$LIC_DIR/LICENSE-zapret.txt"
elif [[ -f "$SRC/LICENSE" ]]; then
    cp "$SRC/LICENSE" "$LIC_DIR/LICENSE-zapret.txt"
elif [[ -f "$SRC/LICENSE.txt" ]]; then
    cp "$SRC/LICENSE.txt" "$LIC_DIR/LICENSE-zapret.txt"
fi

echo "Verifying nu-engine (${VER})..."
"$OUT/nu-engine" --version >/dev/null
echo "Built $OUT/nu-engine"
