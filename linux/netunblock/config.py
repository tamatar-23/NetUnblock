"""Key=value configuration persistence and donation metadata loader."""
import os
import tempfile
from typing import Dict

from . import find_asset

SYSTEM_CONFIG_PATH = "/etc/netunblock/settings.conf"


def get_system_config_path() -> str:
    """Return the system/daemon configuration path, respecting NETUNBLOCK_CONFIG."""
    env = os.environ.get("NETUNBLOCK_CONFIG")
    if env:
        return env
    return SYSTEM_CONFIG_PATH


def get_user_ui_config_path() -> str:
    """Return the per-user UI preferences path under XDG_CONFIG_HOME."""
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "netunblock", "ui.conf")


def load_kv(path: str) -> Dict[str, str]:
    """Load key=value lines; supports Windows v1.0 single-line mode index format."""
    data: Dict[str, str] = {}
    if not path or not os.path.isfile(path):
        return data
    try:
        with open(path, "r", encoding="utf-8") as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    k, v = line.split("=", 1)
                    if k:
                        data[k.strip()] = v.strip()
                else:
                    data["mode"] = line
    except OSError:
        pass
    return data


def save_kv(path: str, data: Dict[str, str], mode: int = 0o644) -> None:
    """Atomically write key=value pairs to path."""
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".nu-cfg-", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            for k in sorted(data.keys()):
                f.write(f"{k}={data[k]}\n")
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def load_donate() -> Dict[str, str]:
    """Load donation settings from donate.txt."""
    path = find_asset("donate.txt")
    return load_kv(path) if path else {}
