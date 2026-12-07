#!/usr/bin/env bash
# Cleanly removes NetUnblock and restores firewall, DNS, and /etc/hosts.
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
    exec sudo -E bash "$0" "$@"
fi

echo "Uninstalling NetUnblock..."

if command -v systemctl >/dev/null 2>&1; then
    systemctl stop netunblock.service 2>/dev/null || true
    systemctl disable netunblock.service 2>/dev/null || true
fi

if [[ -d /opt/netunblock/lib ]]; then
    PYTHONPATH=/opt/netunblock/lib python3 -c "
from netunblock.firewall import FirewallManager
from netunblock.dns import DnsController, set_discord_hosts
FirewallManager().teardown()
DnsController().disable()
set_discord_hosts(False)
" 2>/dev/null || true
fi

pkill -x nu-engine 2>/dev/null || true
nft delete table inet netunblock 2>/dev/null || true
ip link del netunblock-dns 2>/dev/null || true

rm -f /usr/local/bin/netunblock /usr/bin/netunblock
rm -f /etc/systemd/system/netunblock.service /usr/lib/systemd/system/netunblock.service
rm -f /usr/share/polkit-1/actions/org.netunblock.policy
rm -f /usr/share/applications/netunblock.desktop
rm -f /usr/share/icons/hicolor/scalable/apps/netunblock*.svg
rm -rf /opt/netunblock /run/netunblock /etc/netunblock

systemctl daemon-reload 2>/dev/null || true
gtk-update-icon-cache -f /usr/share/icons/hicolor 2>/dev/null || true
update-desktop-database /usr/share/applications 2>/dev/null || true

echo "NetUnblock removed cleanly."
