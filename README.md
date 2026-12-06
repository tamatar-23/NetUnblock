# NetUnblock

A one-click Windows app for getting past **DPI website blocking** on networks that block sites and apps like Discord, Steam and Reddit. It is not a VPN: your traffic does not go through any outside server, so you keep full speed and normal latency.

<p align="center">
  <a href="https://github.com/violet-non-rendered-object/NetUnblock/releases/latest/download/NetUnblock.zip"><img src="https://img.shields.io/badge/Download%20for%20Windows-NetUnblock.zip-2ea44f?style=for-the-badge&logo=windows&logoColor=white" alt="Download NetUnblock for Windows"></a>
  <br>
  <sub>Windows 10 / 11 (64-bit) &middot; <a href="https://github.com/violet-non-rendered-object/NetUnblock/releases">All releases</a></sub>
</p>

## How to use
1. Download **NetUnblock.zip** and extract it to a permanent folder, for example `C:\NetUnblock`. Don't run it from inside the zip or from Downloads; auto-start remembers the folder it was started from.
2. Run **NetUnblock.exe** and click **Yes** on the admin prompt.
3. Keep the default **Mode 5** and click **START**.
4. Open a blocked site. If it still doesn't load, click **STOP**, try another Mode (start with Mode 1) and **START** again.
5. Tick the extras you need:
   - **Run automatically when Windows starts**: keeps the bypass on after every restart.
   - **Discord fix**: Discord text, updates and voice. Fully quit Discord (tray icon > Quit Discord) and reopen it.
   - **Valorant fix**: Riot Client, Valorant patching and the friends list. Exit the Riot Client from its tray icon and reopen it.
6. Click the window's **X** to hide it in the tray (minimize keeps it on the taskbar); the bypass keeps running. Right-click the tray icon > **Exit** turns everything off. If the icon is under the **^** arrow, drag it onto the taskbar.

### Which mode?
| Mode | Use it when |
|---|---|
| Mode 1 - Fragment + reverse | Try this first if Mode 5 doesn't open a site. |
| Mode 2 - Fragment by SNI | Mode 1 doesn't open a site. |
| Mode 3 - Fake packets | Modes 1 and 2 fail. |
| Mode 4 - Basic | Lightest; for networks with simple blocking. |
| Mode 5 - Fixed TTL | **Default. Use it for most games and apps**: game launchers, logins, updates, anti-cheat and stores. Tested working for Valorant, HoYoverse games, Steam, Discord and Reddit. |

### Valorant
1. Tick **Valorant fix**, keep **Mode 5** and click **START**.
2. Exit the Riot Client from its tray icon, then open Valorant again.
3. Don't **Exit** NetUnblock during a match. It switches DNS back and the game disconnects.

NetUnblock only affects logins, updates, chat and Vanguard. In-match traffic doesn't pass through it, so high ping or jitter in a match (in any game) comes from the network itself (weak Wi-Fi, a busy shared network). A cable, 5 GHz Wi-Fi or Valorant's *Network Buffering: Moderate* setting helps there.

### Games (any game, not just Valorant)
Mode 5 is the general setting for games. Keep **Mode 5** on, click **START**, then open the game's launcher. It gets the launcher, login, downloads, updates and anti-cheat through.
- **HoYoverse games** (Genshin Impact, Honkai: Star Rail, Zenless Zone Zero): works on Mode 5 with no extra checkbox.
- **Valorant**: also tick **Valorant fix** (see above).
- **A game that still won't log in or update on Mode 5**: STOP, try Mode 1, then Modes 2 to 4, and START again. Use **Test sites** to check each one.
- Ping and lag inside a match aren't affected by any Mode; that traffic doesn't pass through NetUnblock.

### Troubleshooting
- **"Windows protected your PC"**: the app isn't code-signed. Click *More info > Run anyway*. If Smart App Control blocks it, it has to be turned off in Windows Security > App & browser control.
- **Auto-start stopped working after moving the folder**: untick and tick *Run automatically* again from the new folder.
- **Nothing opens at all**: try each Mode; some networks only allow one of them.

## What it changes on your PC
- Installs a Windows service named **NetUnblock** (only when *Run automatically* is ticked) and a sign-in task that opens the app in the tray.
- Loads the WinDivert network driver while the bypass is on.
- With **Discord fix** or **Valorant fix** ticked, sets your network adapter's DNS to a small DNS server built into the app (127.0.0.1). **Exit** puts your normal DNS back.

## Uninstall
Untick *Run automatically*, *Discord fix* and *Valorant fix*, click **STOP**, then **Exit** from the tray icon and delete the folder.

## Privacy policy
This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it.

## Support the project
India (UPI): `illusiont@ptyes` &middot; Outside India: [Ko-fi](https://ko-fi.com/nonrender77)

## License
NetUnblock is MIT licensed. It includes open-source components under their own licenses; see the `licenses` folder in the download.
