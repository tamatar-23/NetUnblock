# NetUnblock

A simple one-click Windows app for getting past **DPI website blocking** on Wi-Fi networks that block sites like Discord, Steam and Reddit.

It's **not a VPN**. Your traffic doesn't go through any outside server, so you keep **full speed and normal latency**. It runs [GoodbyeDPI](https://github.com/ValdikSS/GoodbyeDPI), which changes how your PC starts each secure connection so the network filter can't read which site you're visiting.

<p align="center">
  <a href="https://github.com/violet-non-rendered-object/NetUnblock/releases/latest/download/NetUnblock.zip"><img src="https://img.shields.io/badge/Download%20for%20Windows-NetUnblock.zip-2ea44f?style=for-the-badge&logo=windows&logoColor=white" alt="Download NetUnblock for Windows"></a>
  <br>
  <sub>Windows 10 / 11 (64-bit) &middot; <a href="https://github.com/violet-non-rendered-object/NetUnblock/releases">All releases</a></sub>
</p>

![NetUnblock](docs/screenshot.png)

## Features
- **One button**: START / STOP
- **4 bypass modes**. If one doesn't work on your network, pick another.
- **Auto-start**: runs in the background every time Windows starts (as a Windows service)
- **Discord fix**: for networks that also block Discord's server addresses. It fixes the app getting stuck on "Checking for updates" **and voice calls / screen share stuck on "RTC Connecting"**. A tiny DNS server built into the app sends only Discord's names, including its random voice servers, to a reachable address. Games and everything else use your normal DNS, and their traffic never passes through it.
- **Test sites**: shows whether Reddit, Steam, Discord and Google open, and how fast
- **Runs in the background**: closing the window hides it to the system tray (the icon near the clock, which shows a green dot when ON). Click the icon to reopen it, or right-click → **Exit** to quit.

## How to use
1. **[Download NetUnblock.zip](https://github.com/violet-non-rendered-object/NetUnblock/releases/latest/download/NetUnblock.zip)** and extract it anywhere.
2. Double-click **NetUnblock.exe** and click **Yes** on the admin prompt (the bypass needs admin rights).
3. Click **START**.
4. Click **Test sites**. If sites still say BLOCKED, choose another **Mode** and test again.
5. Optional:
   - Tick **Run automatically when Windows starts** so you never have to open it again.
   - If Discord is stuck on "Checking for updates", or voice calls won't connect, tick **Discord fix**. Then fully quit Discord (tray icon → Quit Discord) and reopen it. Keep NetUnblock running (it can sit in the tray) for voice to keep working. **Exit** puts your normal DNS back.

Keep the `bin` folder next to `NetUnblock.exe`.

## Why does Windows Defender / SmartScreen warn?
GoodbyeDPI uses the WinDivert driver to edit network packets, and some antivirus programs flag that kind of tool. The app is also unsigned. Everything is open source: you can read [`src/NetUnblock.cs`](src/NetUnblock.cs) and build it yourself.

## Build from source
Needs only Windows 10/11 (the C# compiler is built into .NET Framework 4.x):
```
build.cmd
```
It downloads the official GoodbyeDPI release, compiles `NetUnblock.exe`, and creates `dist\NetUnblock.zip`.

## Uninstall
1. Untick **Auto-start** and **Discord fix**.
2. Click **STOP**.
3. Delete the folder.

## Modes
| Mode | GoodbyeDPI arguments |
|---|---|
| 1 (recommended) | `-5 -e1 --native-frag --reverse-frag` |
| 2 | `-9 --frag-by-sni` |
| 3 | `-9 --fake-gen=5 --fake-from-hex=160301` |
| 4 | `-9` |

## Support the project
If NetUnblock helped you, you can support it:

**India (UPI):** scan with GPay, PhonePe, Paytm or any UPI app, or send to `illusiont@ptyes`

<img src="docs/upi_qr.png" width="200" alt="UPI QR code">

**Outside India (card / PayPal) via Ko-fi:**

[![Ko-fi](https://img.shields.io/badge/Support%20on%20Ko--fi-FF5E5B?style=for-the-badge&logo=kofi&logoColor=white)](https://ko-fi.com/nonrender77)

You can also click **Buy me a coffee** inside the app.

## Disclaimer
For educational use and for getting past censorship. Respect your network's rules and your local laws. You use this at your own risk.

## Credits
- [GoodbyeDPI](https://github.com/ValdikSS/GoodbyeDPI) by ValdikSS (Apache 2.0)
- [WinDivert](https://github.com/basil00/WinDivert) by basil00 (LGPL v3)

NetUnblock itself is MIT licensed.
