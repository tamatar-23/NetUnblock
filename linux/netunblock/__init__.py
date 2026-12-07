"""NetUnblock for Linux."""
import os

VERSION = "1.5.0"

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
_PKG_PARENT = os.path.dirname(_PKG_DIR)
_LINUX_DIR = os.path.dirname(_PKG_PARENT) if os.path.basename(_PKG_PARENT) == "lib" else _PKG_PARENT
_REPO_ROOT = os.path.dirname(_LINUX_DIR)


def find_app_root():
    """Return the directory containing NetUnblock's bundled resources."""
    env_root = os.environ.get("NETUNBLOCK_ROOT")
    if env_root and os.path.isdir(env_root):
        return os.path.abspath(env_root)
    if os.path.isdir(os.path.join(_LINUX_DIR, "ui")) or os.path.isfile(os.path.join(_LINUX_DIR, "bin", "nu-engine")):
        return _LINUX_DIR
    if os.path.isdir("/opt/netunblock"):
        return "/opt/netunblock"
    return _LINUX_DIR


def find_engine():
    """Locate the nu-engine binary across portable, installed, and repo dev layouts."""
    candidates = [
        os.path.join(find_app_root(), "bin", "nu-engine"),
        os.path.join(_LINUX_DIR, "bin", "nu-engine"),
        os.path.join(_REPO_ROOT, "dist", "linux", "NetUnblock", "bin", "nu-engine"),
        "/opt/netunblock/bin/nu-engine",
    ]
    for path in candidates:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return candidates[0]


def find_ui_html():
    """Locate the Linux Light/Dark index.html UI file."""
    candidates = [
        os.path.join(find_app_root(), "ui", "index.html"),
        os.path.join(_LINUX_DIR, "ui", "index.html"),
        "/opt/netunblock/ui/index.html",
        os.path.join(_REPO_ROOT, "src", "ui", "index.html"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return candidates[0]


def find_assets_dir():
    """Locate the assets directory (SVG icons, donate.txt, upi_qr.png)."""
    candidates = [
        os.path.join(find_app_root(), "assets"),
        os.path.join(_LINUX_DIR, "assets"),
        "/opt/netunblock/assets",
    ]
    for path in candidates:
        if os.path.isdir(path):
            return path
    return candidates[0]


def find_asset(name):
    """Locate a named asset file across assets/ and src/ fallbacks."""
    candidates = [
        os.path.join(find_assets_dir(), name),
        os.path.join(_LINUX_DIR, "assets", name),
        os.path.join(_REPO_ROOT, "src", name),
        os.path.join("/opt/netunblock/assets", name),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None
