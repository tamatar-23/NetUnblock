#!/usr/bin/env python3
"""Generate SVG icons for NetUnblock (main app icon + green/red tray icons)."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))

BASE = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
  <rect x="8" y="8" width="240" height="240" rx="56" ry="56" fill="#5865f2"/>
  <path d="M102 122 V98 A42 42 0 0 1 186 98 V122" fill="none" stroke="#ffffff" stroke-width="20" stroke-linecap="round"/>
  <rect x="64" y="118" width="128" height="96" rx="18" ry="18" fill="#ffffff"/>
  <circle cx="128" cy="158" r="12" fill="#5865f2"/>
  <rect x="123" y="162" width="10" height="28" rx="3" fill="#5865f2"/>{badge}
</svg>
'''

DOT = '''
  <circle cx="204" cy="204" r="44" fill="#ffffff"/>
  <circle cx="204" cy="204" r="32" fill="{color}"/>'''


def main():
    files = {
        "netunblock.svg": BASE.format(badge=""),
        "netunblock-on.svg": BASE.format(badge=DOT.format(color="#2ecc71")),
        "netunblock-off.svg": BASE.format(badge=DOT.format(color="#e74c3c")),
    }
    for name, content in files.items():
        path = os.path.join(HERE, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        print("wrote", path)


if __name__ == "__main__":
    main()
