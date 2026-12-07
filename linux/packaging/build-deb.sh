#!/usr/bin/env bash
# Builds a .deb package from the staged portable payload directory.
# Usage: build-deb.sh <version> <arch> <payload_dir> <out_deb>
set -euo pipefail

VER="${1:?version}"
ARCH="${2:?arch}"
PAYLOAD="${3:?payload dir}"
OUT_DEB="${4:?output deb path}"

case "$ARCH" in
    x86_64|amd64) DEB_ARCH="amd64" ;;
    aarch64|arm64) DEB_ARCH="arm64" ;;
    *) DEB_ARCH="$ARCH" ;;
esac

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

mkdir -p "$STAGE/DEBIAN" \
         "$STAGE/opt/netunblock" \
         "$STAGE/usr/bin" \
         "$STAGE/usr/lib/systemd/system" \
         "$STAGE/usr/share/polkit-1/actions" \
         "$STAGE/usr/share/applications" \
         "$STAGE/usr/share/icons/hicolor/scalable/apps"

cp -a "$PAYLOAD/." "$STAGE/opt/netunblock/"
ln -s /opt/netunblock/netunblock "$STAGE/usr/bin/netunblock"
install -m 644 "$PAYLOAD/packaging/netunblock.service" "$STAGE/usr/lib/systemd/system/netunblock.service"
install -m 644 "$PAYLOAD/packaging/org.netunblock.policy" "$STAGE/usr/share/polkit-1/actions/org.netunblock.policy"
install -m 644 "$PAYLOAD/packaging/netunblock.desktop" "$STAGE/usr/share/applications/netunblock.desktop"

for icon in netunblock.svg netunblock-on.svg netunblock-off.svg; do
    install -m 644 "$PAYLOAD/assets/$icon" "$STAGE/usr/share/icons/hicolor/scalable/apps/$icon"
done

cat > "$STAGE/DEBIAN/control" <<EOF
Package: netunblock
Version: ${VER}
Section: net
Priority: optional
Architecture: ${DEB_ARCH}
Maintainer: NetUnblock Contributors <noreply@github.com>
Depends: python3, python3-gi, gir1.2-gtk-4.0 | gir1.2-gtk-3.0, gir1.2-webkit-6.0 | gir1.2-webkit2-4.1, nftables | iptables, iproute2, policykit-1 | pkexec
Description: One-click DPI bypass for Linux (no VPN, no lag)
 NetUnblock bypasses DPI website and app blocking without routing
 traffic through an external VPN server.
EOF

cat > "$STAGE/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if command -v systemctl >/dev/null 2>&1; then
    systemctl daemon-reload >/dev/null 2>&1 || true
fi
gtk-update-icon-cache -f /usr/share/icons/hicolor >/dev/null 2>&1 || true
update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
EOF
chmod 0755 "$STAGE/DEBIAN/postinst"

cat > "$STAGE/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = "remove" ] || [ "$1" = "purge" ]; then
    if command -v systemctl >/dev/null 2>&1; then
        systemctl stop netunblock.service >/dev/null 2>&1 || true
        systemctl disable netunblock.service >/dev/null 2>&1 || true
    fi
    PYTHONPATH=/opt/netunblock/lib python3 -c "
from netunblock.firewall import FirewallManager
from netunblock.dns import DnsController, set_discord_hosts
FirewallManager().teardown()
DnsController().disable()
set_discord_hosts(False)
" >/dev/null 2>&1 || true
fi
EOF
chmod 0755 "$STAGE/DEBIAN/prerm"

cat > "$STAGE/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = "purge" ]; then
    rm -rf /run/netunblock /etc/netunblock
fi
if command -v systemctl >/dev/null 2>&1; then
    systemctl daemon-reload >/dev/null 2>&1 || true
fi
EOF
chmod 0755 "$STAGE/DEBIAN/postrm"

mkdir -p "$(dirname "$OUT_DEB")"
dpkg-deb --build --root-owner-group "$STAGE" "$OUT_DEB"
echo "Built $OUT_DEB"
