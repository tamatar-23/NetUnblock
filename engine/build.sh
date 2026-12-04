#!/usr/bin/env bash
# Builds bin/nu-engine.exe from source: GoodbyeDPI + the WinDivert user-mode library, linked
# into one executable. Also fetches the WinDivert64.sys driver (already signed by its author).
# Needs a 64-bit MinGW toolchain (gcc, windres), curl, unzip and sha256sum (MSYS2 MINGW64 shell).
# Usage: engine/build.sh <version, e.g. 1.4.0> <output dir>
set -euo pipefail
VER="${1:?version}"; OUT="${2:?output dir}"
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$(mktemp -d)"
mkdir -p "$OUT"

fetch() {  # url sha256 file
    curl -fsSL --retry 3 -o "$WORK/$3" "$1"
    echo "$2  $WORK/$3" | sha256sum -c -
}
# Pinned upstream sources (verified by hash)
fetch https://github.com/ValdikSS/GoodbyeDPI/archive/refs/tags/0.2.3rc3.zip \
      b2b86c5b204f3034f1eeaba0a5622ce9da3c7d1fce778bdf2562a17d7c367d07 gdpi-src.zip
fetch https://github.com/basil00/WinDivert/archive/refs/tags/v2.2.2.zip \
      65ec79c9e6afa99f648a3f4d1f6db794640b40d0b65bd438770ea503ee14ecb7 windivert-src.zip
# Official GoodbyeDPI release: used only for the signed WinDivert64.sys driver it contains
fetch https://github.com/ValdikSS/GoodbyeDPI/releases/download/0.2.3rc3/goodbyedpi-0.2.3rc3-2.zip \
      37f96b32d050dadcc930a639eba68e1ccd57ed5c04a5f77dfca908f01905a4c5 gdpi-release.zip
(cd "$WORK" && unzip -q gdpi-src.zip && unzip -q windivert-src.zip && unzip -q gdpi-release.zip -d rel)

G="$WORK/GoodbyeDPI-0.2.3rc3/src"
W="$WORK/WinDivert-2.2.2"
IFS=. read -r A B C <<<"$VER"

windres -I"$HERE" -DNU_VER_COMMA="$A,$B,${C:-0},0" -DNU_VER_STR="\\\"$A.$B.${C:-0}.0\\\"" \
    "$HERE/nu-engine.rc" -O coff -o "$WORK/nu-engine-rc.o"

gcc -O2 -Wno-pointer-to-int-cast -Wno-int-to-pointer-cast -I"$W/include" -I"$W/dll" \
    -c "$HERE/nu_windivert.c" -o "$WORK/windivert.o"

SRCS=("$G"/*.c "$G"/utils/*.c)
gcc -std=c99 -O2 -D_FORTIFY_SOURCE=2 -fstack-protector-strong -DWINDIVERTEXPORT=extern \
    -I"$W/include" "${SRCS[@]}" "$WORK/windivert.o" "$WORK/nu-engine-rc.o" \
    -Wl,--dynamicbase,--nxcompat,--high-entropy-va -static -s \
    -lws2_32 -ladvapi32 -lkernel32 \
    -o "$OUT/nu-engine.exe"

cp "$WORK/rel/goodbyedpi-0.2.3rc3-2/x86_64/WinDivert64.sys" "$OUT/"
# Licenses of everything inside nu-engine.exe and the driver
mkdir -p "$OUT/../licenses"
cp "$WORK/GoodbyeDPI-0.2.3rc3/LICENSE" "$OUT/../licenses/LICENSE-goodbyedpi.txt"
cp "$W/LICENSE" "$OUT/../licenses/LICENSE-windivert.txt"
cp "$WORK/rel/goodbyedpi-0.2.3rc3-2/licenses/"* "$OUT/../licenses/" 2>/dev/null || true
rm -rf "$WORK"
echo "built $OUT/nu-engine.exe"
