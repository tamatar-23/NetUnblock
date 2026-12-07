%global debug_package %{nil}
%define _build_id_links none

Name:           netunblock
Version:        %{_nu_version}
Release:        1%{?dist}
Summary:        One-click DPI bypass for Linux (no VPN, no lag)
License:        MIT
URL:            https://github.com/violet-non-rendered-object/NetUnblock
AutoReqProv:    no
Requires:       python3
Requires:       python3-gobject
Requires:       (webkitgtk6.0 or webkit2gtk4.1)
Requires:       nftables
Requires:       iproute
Requires:       polkit

%description
NetUnblock is a one-click DPI bypass app for getting past ISP website
and app blocking without routing traffic through a VPN server.

%install
rm -rf %{buildroot}
mkdir -p %{buildroot}/opt/netunblock
cp -a %{_nu_payload}/. %{buildroot}/opt/netunblock/

mkdir -p %{buildroot}/usr/bin
ln -s /opt/netunblock/netunblock %{buildroot}/usr/bin/netunblock

mkdir -p %{buildroot}/usr/lib/systemd/system
install -m 644 %{_nu_payload}/packaging/netunblock.service %{buildroot}/usr/lib/systemd/system/netunblock.service

mkdir -p %{buildroot}/usr/share/polkit-1/actions
install -m 644 %{_nu_payload}/packaging/org.netunblock.policy %{buildroot}/usr/share/polkit-1/actions/org.netunblock.policy

mkdir -p %{buildroot}/usr/share/applications
install -m 644 %{_nu_payload}/packaging/netunblock.desktop %{buildroot}/usr/share/applications/netunblock.desktop

mkdir -p %{buildroot}/usr/share/icons/hicolor/scalable/apps
for icon in netunblock.svg netunblock-on.svg netunblock-off.svg; do
    install -m 644 %{_nu_payload}/assets/${icon} %{buildroot}/usr/share/icons/hicolor/scalable/apps/${icon}
done

%post
systemctl daemon-reload >/dev/null 2>&1 || :
gtk-update-icon-cache -f /usr/share/icons/hicolor >/dev/null 2>&1 || :
update-desktop-database /usr/share/applications >/dev/null 2>&1 || :

%preun
if [ "$1" -eq 0 ]; then
    systemctl stop netunblock.service >/dev/null 2>&1 || :
    systemctl disable netunblock.service >/dev/null 2>&1 || :
    PYTHONPATH=/opt/netunblock/lib python3 -c "
from netunblock.firewall import FirewallManager
from netunblock.dns import DnsController, set_discord_hosts
FirewallManager().teardown()
DnsController().disable()
set_discord_hosts(False)
" >/dev/null 2>&1 || :
fi

%postun
if [ "$1" -eq 0 ]; then
    rm -rf /run/netunblock /etc/netunblock
fi
systemctl daemon-reload >/dev/null 2>&1 || :
gtk-update-icon-cache -f /usr/share/icons/hicolor >/dev/null 2>&1 || :
update-desktop-database /usr/share/applications >/dev/null 2>&1 || :

%files
/opt/netunblock
/usr/bin/netunblock
/usr/lib/systemd/system/netunblock.service
/usr/share/polkit-1/actions/org.netunblock.policy
/usr/share/applications/netunblock.desktop
/usr/share/icons/hicolor/scalable/apps/netunblock.svg
/usr/share/icons/hicolor/scalable/apps/netunblock-on.svg
/usr/share/icons/hicolor/scalable/apps/netunblock-off.svg
