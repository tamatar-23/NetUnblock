# NetUnblock

A one-click Windows app for getting past **DPI website blocking** on networks that block sites and apps like Discord, Steam and Reddit. It is not a VPN: your traffic does not go through any outside server, so you keep full speed and normal latency.

<p align="center">
  <a href="https://github.com/violet-non-rendered-object/NetUnblock/releases/latest/download/NetUnblock.zip"><img src="https://img.shields.io/badge/Download%20for%20Windows-NetUnblock.zip-2ea44f?style=for-the-badge&logo=windows&logoColor=white" alt="Download NetUnblock for Windows"></a>
  <br>
  <sub>Windows 10 / 11 (64-bit) &middot; <a href="https://github.com/violet-non-rendered-object/NetUnblock/releases">All releases</a></sub>
</p>

## How to use
1. Download **NetUnblock.zip** and extract it to a permanent folder (for example `C:\NetUnblock`).
2. Run **NetUnblock.exe** and click **Yes** on the admin prompt.
3. Click **START**. If sites still don't open, choose another **Mode**.
4. Optional: **Run automatically when Windows starts**, **Discord fix**, **Valorant fix**.

## What it changes on your PC
- Installs a Windows service named **NetUnblock** (only when *Run automatically* is ticked) and a sign-in task that opens the app in the tray.
- Loads the WinDivert network driver while the bypass is on.
- With **Discord fix** or **Valorant fix** ticked, sets your network adapter's DNS to a small DNS server built into the app (127.0.0.1). **Exit** puts your normal DNS back.

## Uninstall
Untick *Run automatically*, *Discord fix* and *Valorant fix*, click **STOP**, then **Exit** from the tray icon and delete the folder.

## Code signing policy
Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org).

- Committers and approvers: [violet-non-rendered-object](https://github.com/violet-non-rendered-object)
- Every release is built from this repository's source code by GitHub Actions ([workflow](.github/workflows/release.yml)) and each signing request is approved manually.

## Privacy policy
This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it.

## Support the project
India (UPI): `illusiont@ptyes` &middot; Outside India: [Ko-fi](https://ko-fi.com/nonrender77)

## License
NetUnblock is MIT licensed. It includes open-source components under their own licenses; see the `licenses` folder in the download.
