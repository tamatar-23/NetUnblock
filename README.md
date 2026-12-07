# NetUnblock

A one-click Windows & Linux app for getting past **DPI website blocking** on networks that block sites and apps like Discord, Steam and Reddit. It is not a VPN: your traffic does not go through any outside server, so you keep full speed and normal latency.

<p align="center">
  <a href="https://github.com/violet-non-rendered-object/NetUnblock/releases/latest/download/NetUnblock-Setup.exe"><img src="https://img.shields.io/badge/Download%20for%20Windows-NetUnblock--Setup.exe-2ea44f?style=for-the-badge&logo=windows&logoColor=white" alt="Download NetUnblock for Windows"></a>
  <a href="https://github.com/violet-non-rendered-object/NetUnblock/releases/latest"><img src="https://img.shields.io/badge/Download%20for%20Linux-.rpm%20%7C%20.deb%20%7C%20.tar.gz-3584e4?style=for-the-badge&logo=linux&logoColor=white" alt="Download NetUnblock for Linux"></a>
  <br>
  <sub>Windows 10 / 11 (64-bit) &middot; <a href="https://github.com/violet-non-rendered-object/NetUnblock/releases/latest/download/NetUnblock.zip">Portable zip</a> &middot; Linux (Fedora / Ubuntu / Debian / portable) &middot; <a href="https://github.com/violet-non-rendered-object/NetUnblock/releases">All releases</a></sub>
</p>

## How to use
1. Download **NetUnblock-Setup.exe** and run it (click **Yes** on the admin prompt). It installs NetUnblock, adds Start menu and optional desktop shortcuts, and keeps your settings when updating. Prefer no installer? Extract **NetUnblock.zip** to a permanent folder such as `C:\NetUnblock` and run **NetUnblock.exe**.
2. Keep the default **Mode 5 · Fixed TTL** and switch NetUnblock **on** with the big switch of your theme.
3. Open a blocked site. If it still doesn't load, click the mode and pick another one from the list (start with Mode 1).
4. Turn on the extras you need:
   - **Run automatically when Windows starts**: keeps the bypass on after every restart.
   - **Discord fix**: Discord text, updates and voice. Fully quit Discord (tray icon > Quit Discord) and reopen it.
   - **Valorant fix**: Riot Client, Valorant patching and the friends list. Exit the Riot Client from its tray icon and reopen it.
5. Click the window's **X** to hide it in the tray (minimize keeps it on the taskbar); the bypass keeps running. Right-click the tray icon > **Exit** turns everything off. If the icon is under the **^** arrow, drag it onto the taskbar.

### Themes
The window is an animated scene with its own switches. Click **◐** in the title bar to pick a theme: **Ember Dusk**, **Title Screen**, **Lantern Night**, **Red Moon** or **Violet Peaks**. The same panel can turn animations off. When the window is minimized or in the tray the animation is paused completely and uses no CPU. (If the WebView2 component that ships with Windows is missing, NetUnblock opens a plain window instead.)

### Which mode?
| Mode | Use it when |
|---|---|
| Mode 1 · Fragment | Try this first if Mode 5 doesn't open a site. |
| Mode 2 · SNI split | Mode 1 doesn't open a site. |
| Mode 3 · Fake packets | Modes 1 and 2 fail. |
| Mode 4 · Basic | Lightest; for networks with simple blocking. |
| Mode 5 · Fixed TTL | **Default. Use it for most games and apps**: game launchers, logins, updates, anti-cheat and stores. Tested working for Valorant, HoYoverse games, Steam, Discord and Reddit. |

### Valorant
1. Turn on **Valorant fix**, keep **Mode 5** and switch NetUnblock on.
2. Exit the Riot Client from its tray icon, then open Valorant again.
3. Don't **Exit** NetUnblock during a match. It switches DNS back and the game disconnects.

NetUnblock only affects logins, updates, chat and Vanguard. In-match traffic doesn't pass through it, so high ping or jitter in a match (in any game) comes from the network itself (weak Wi-Fi, a busy shared network). A cable, 5 GHz Wi-Fi or Valorant's *Network Buffering: Moderate* setting helps there.

### Games (any game, not just Valorant)
Mode 5 is the general setting for games. Keep **Mode 5** on, switch NetUnblock on, then open the game's launcher. It gets the launcher, login, downloads, updates and anti-cheat through.
- **HoYoverse games** (Genshin Impact, Honkai: Star Rail, Zenless Zone Zero): works on Mode 5 with no extra checkbox.
- **Valorant**: also tick **Valorant fix** (see above).
- **A game that still won't log in or update on Mode 5**: pick Mode 1, then Modes 2 to 4. Use **Test sites** to check each one.
- Ping and lag inside a match aren't affected by any Mode; that traffic doesn't pass through NetUnblock.

### Troubleshooting
- **"Windows protected your PC"**: the app isn't code-signed. Click *More info > Run anyway*. If Smart App Control blocks it, it has to be turned off in Windows Security > App & browser control.
- **Auto-start stopped working after moving the folder** (zip version): turn *Start with Windows* off and on again from the new folder.
- **Nothing opens at all**: try each Mode; some networks only allow one of them.

## What it changes on your PC
- Installs a Windows service named **NetUnblock** (only when *Run automatically* is ticked) and a sign-in task that opens the app in the tray.
- Loads the WinDivert network driver while the bypass is on.
- With **Discord fix** or **Valorant fix** ticked, sets your network adapter's DNS to a small DNS server built into the app (127.0.0.1). **Exit** puts your normal DNS back.

## Uninstall
Installed with the setup: **Settings > Apps > NetUnblock > Uninstall**. It turns NetUnblock off and undoes everything it changed.
Zip version: turn off *Start with Windows*, *Discord fix* and *Valorant fix*, switch NetUnblock off, **Exit** from the tray icon and delete the folder.

## Linux
NetUnblock runs natively on Linux (Wayland and X11) using [zapret](https://github.com/bol-van/zapret) (`nfqws`), `nftables`/`iptables` NFQUEUE rules, and the same animated themed UI inside WebKitGTK.

### Install or run portable
- **Fedora / RHEL / openSUSE**: `sudo dnf install ./netunblock-*.rpm`
- **Ubuntu / Debian**: `sudo apt install ./netunblock_*.deb`
- **Portable `.tar.gz`**: extract and run `./netunblock` directly (prompts once via Polkit when you start the bypass), or install system-wide with `sudo ./install.sh`.

### CLI usage
You can also control everything from a terminal:
```bash
netunblock start              # Start with saved mode (Mode 5 by default)
netunblock start --mode 1     # Start with Mode 1
netunblock status             # Show bypass, mode, and fix states
netunblock discord on         # Enable Discord hosts + split-DNS fix
netunblock riot on            # Enable Riot CDN split-DNS fix
netunblock autostart on       # Enable systemd service at boot
netunblock test               # Test blocked site reachability
netunblock stop               # Stop bypass and remove firewall rules
```

### What it changes on Linux
- Installs into `/opt/netunblock` with a `netunblock.service` systemd unit (only enabled at boot when *Start with Linux* is on).
- Adds an isolated `table inet netunblock` in `nftables` (or `NETUNBLOCK_OUT`/`NETUNBLOCK_IN` in `iptables`) with `bypass` enabled so traffic never drops if the engine stops.
- With **Discord fix** or **Riot CDN fix** on, runs a local split-DNS server on a dummy `netunblock-dns` link via `systemd-resolved` (leaving your Wi-Fi/Ethernet DNS untouched) and updates `/etc/hosts` for Discord.

### Uninstall (Linux)
- RPM: `sudo dnf remove netunblock`
- DEB: `sudo apt remove netunblock`
- Portable install: `sudo /opt/netunblock/uninstall.sh`

## Privacy policy
This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it.

## Support the project
India (UPI): `illusiont@ptyes` &middot; Outside India: [Ko-fi](https://ko-fi.com/nonrender77)

## License
NetUnblock is MIT licensed. It includes open-source components under their own licenses; see the `licenses` folder in the download.
