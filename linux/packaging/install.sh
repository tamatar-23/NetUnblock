#!/usr/bin/env bash
# Installs portable NetUnblock bundle system-wide on Linux.
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
    exec sudo -E bash "$0" "$@"
fi

SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="/opt/netunblock"

echo "Installing NetUnblock into ${DEST}..."
systemctl stop netunblock.service 2>/dev/null || true

rm -rf "${DEST}"
mkdir -p "${DEST}"
cp -a "${SRC}/." "${DEST}/"
chmod 0755 "${DEST}/netunblock" "${DEST}/bin/nu-engine" "${DEST}/bin/netunblockd" "${DEST}/install.sh" "${DEST}/uninstall.sh"

ln -sf "${DEST}/netunblock" /usr/local/bin/netunblock

install -Dm644 "${SRC}/packaging/netunblock.service" /etc/systemd/system/netunblock.service
install -Dm644 "${SRC}/packaging/org.netunblock.policy" /usr/share/polkit-1/actions/org.netunblock.policy
install -Dm644 "${SRC}/packaging/netunblock.desktop" /usr/share/applications/netunblock.desktop

for icon in netunblock.svg netunblock-on.svg netunblock-off.svg; do
    install -Dm644 "${SRC}/assets/${icon}" "/usr/share/icons/hicolor/scalable/apps/${icon}"
done

systemctl daemon-reload
gtk-update-icon-cache -f /usr/share/icons/hicolor 2>/dev/null || true
update-desktop-database /usr/share/applications 2>/dev/null || true

echo "Installed NetUnblock. Launch from your app menu or run: netunblock"
