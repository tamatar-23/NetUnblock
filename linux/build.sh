#!/usr/bin/env bash
# Builds NetUnblock for Linux: portable bundle (.tar.gz) and optional .rpm / .deb packages.
# Usage: linux/build.sh [--from-source|--prebuilt] [--rpm] [--deb]
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
cd "$ROOT"

ENGINE_MODE="auto"
MAKE_RPM=0
MAKE_DEB=0

for arg in "$@"; do
    case "$arg" in
        --from-source|--prebuilt) ENGINE_MODE="$arg" ;;
        --rpm) MAKE_RPM=1 ;;
        --deb) MAKE_DEB=1 ;;
        -h|--help)
            echo "Usage: $0 [--from-source|--prebuilt] [--rpm] [--deb]"
            exit 0
            ;;
        *)
            echo "Unknown option: $arg" >&2
            exit 1
            ;;
    esac
done

if [[ -z "${VERSION:-}" ]]; then
    VERSION="$(grep -oP 'AssemblyFileVersion\("\K[0-9]+\.[0-9]+\.[0-9]+' src/NetUnblock.cs || echo "1.5.0")"
fi
ARCH="$(uname -m)"
DIST_DIR="$ROOT/dist"
PAYLOAD="$DIST_DIR/linux/NetUnblock"

echo "Building NetUnblock ${VERSION} for Linux (${ARCH})..."

# 1. Ensure shared UI is built
if [[ ! -f src/ui/index.html ]] || [[ ui-src/app.js -nt src/ui/index.html ]] || [[ ui-src/scene.js -nt src/ui/index.html ]]; then
    python3 ui-src/build_ui.py
fi

# 2. Ensure SVG icons are generated
if [[ ! -f linux/assets/netunblock.svg ]]; then
    python3 linux/assets/make_icons.py
fi

# 3. Stage portable bundle
rm -rf "$PAYLOAD"
mkdir -p "$PAYLOAD/bin" "$PAYLOAD/lib" "$PAYLOAD/ui" "$PAYLOAD/assets" "$PAYLOAD/packaging" "$PAYLOAD/licenses"

# 4. Build / fetch nu-engine
bash linux/engine/build.sh "$VERSION" "$PAYLOAD/bin" "$ENGINE_MODE"

# 5. Copy Python package, UI, assets, licenses, and installers
cp -a linux/netunblock "$PAYLOAD/lib/"
find "$PAYLOAD/lib/netunblock" -name '__pycache__' -exec rm -rf {} +

cp src/ui/index.html "$PAYLOAD/ui/index.html"
cp linux/assets/*.svg "$PAYLOAD/assets/"
cp src/donate.txt "$PAYLOAD/assets/donate.txt"
cp src/upi_qr.png "$PAYLOAD/assets/upi_qr.png"

cp linux/packaging/netunblock.service "$PAYLOAD/packaging/"
cp linux/packaging/org.netunblock.policy "$PAYLOAD/packaging/"
cp linux/packaging/netunblock.desktop "$PAYLOAD/packaging/"
cp linux/packaging/install.sh "$PAYLOAD/install.sh"
cp linux/packaging/uninstall.sh "$PAYLOAD/uninstall.sh"
cp LICENSE "$PAYLOAD/licenses/LICENSE-NetUnblock.txt"

# Launchers
cat > "$PAYLOAD/netunblock" <<'EOF'
#!/usr/bin/env bash
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
export NETUNBLOCK_ROOT="$HERE"
export PYTHONPATH="$HERE/lib${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m netunblock.cli "$@"
EOF

cat > "$PAYLOAD/bin/netunblockd" <<'EOF'
#!/usr/bin/env bash
HERE="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
export NETUNBLOCK_ROOT="$HERE"
export PYTHONPATH="$HERE/lib${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m netunblock.daemon "$@"
EOF

chmod 0755 "$PAYLOAD/netunblock" "$PAYLOAD/bin/netunblockd" "$PAYLOAD/install.sh" "$PAYLOAD/uninstall.sh"

# 6. Create portable tarball
TAR_PATH="$DIST_DIR/NetUnblock-linux-${ARCH}.tar.gz"
tar -C "$DIST_DIR/linux" -czf "$TAR_PATH" NetUnblock
echo "Built $TAR_PATH"

# 7. Optional RPM
if [[ "$MAKE_RPM" -eq 1 ]]; then
    if ! command -v rpmbuild >/dev/null 2>&1; then
        echo "rpmbuild not found; cannot build .rpm" >&2
        exit 1
    fi
    RPM_TOP="$(mktemp -d)"
    trap 'rm -rf "$RPM_TOP"' EXIT
    mkdir -p "$RPM_TOP"/{BUILD,RPMS,SOURCES,SPECS,SRPMS,BUILDROOT}
    rpmbuild -bb \
        --define "_topdir $RPM_TOP" \
        --define "_nu_version $VERSION" \
        --define "_nu_payload $PAYLOAD" \
        linux/packaging/netunblock.spec
    find "$RPM_TOP/RPMS" -name '*.rpm' -exec cp {} "$DIST_DIR/" \;
    ls -lh "$DIST_DIR"/*.rpm
fi

# 8. Optional DEB
if [[ "$MAKE_DEB" -eq 1 ]]; then
    if ! command -v dpkg-deb >/dev/null 2>&1; then
        echo "dpkg-deb not found; cannot build .deb" >&2
        exit 1
    fi
    case "$ARCH" in
        x86_64|amd64) DEB_ARCH="amd64" ;;
        aarch64|arm64) DEB_ARCH="arm64" ;;
        *) DEB_ARCH="$ARCH" ;;
    esac
    bash linux/packaging/build-deb.sh "$VERSION" "$ARCH" "$PAYLOAD" "$DIST_DIR/netunblock_${VERSION}_${DEB_ARCH}.deb"
fi

echo "Done."
