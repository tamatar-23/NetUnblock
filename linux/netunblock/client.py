"""Unix domain socket client for talking to netunblockd."""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from typing import Any, Dict, Optional

from . import find_app_root
from .daemon import DEFAULT_SOCKET_PATH, SERVICE_NAME


class DaemonError(RuntimeError):
    """Raised when daemon communication or authorization fails."""


class DaemonClient:
    """Synchronous JSON-line RPC client for netunblockd."""

    def __init__(self, socket_path: str = DEFAULT_SOCKET_PATH):
        self.socket_path = socket_path

    def ping(self) -> Optional[Dict[str, Any]]:
        """Return daemon status if already reachable, else None."""
        try:
            return self.call("status")
        except Exception:
            return None

    def ensure_daemon(self) -> Dict[str, Any]:
        """Connect to netunblockd, starting systemd service or portable pkexec daemon if needed."""
        st = self.ping()
        if st is not None:
            return st

        if self._systemd_unit_exists() and shutil.which("systemctl"):
            r = subprocess.run(
                ["systemctl", "start", SERVICE_NAME],
                capture_output=True,
                text=True,
                check=False,
            )
            if r.returncode != 0:
                err = (r.stderr or r.stdout).strip()
                raise DaemonError(f"Could not start {SERVICE_NAME}: {err}")
            return self._wait_ready(timeout=6.0)

        pkexec = shutil.which("pkexec")
        if not pkexec:
            raise DaemonError("pkexec not found and netunblock.service is not installed.")

        pkg_parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        app_root = find_app_root()
        env_args = [
            "env",
            f"PYTHONPATH={pkg_parent}",
            f"NETUNBLOCK_ROOT={app_root}",
            sys.executable,
            "-m",
            "netunblock.daemon",
            "--session",
            "--owner-uid",
            str(os.getuid()),
            "--socket",
            self.socket_path,
        ]
        proc = subprocess.Popen(
            [pkexec, *env_args],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        return self._wait_ready(timeout=20.0, proc=proc)

    def _wait_ready(self, timeout: float, proc: Optional[subprocess.Popen] = None) -> Dict[str, Any]:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            st = self.ping()
            if st is not None:
                return st
            if proc is not None and proc.poll() is not None:
                err = (proc.stderr.read() if proc.stderr else "").strip()
                if proc.returncode in (126, 127):
                    raise DaemonError("Authentication cancelled or denied.")
                raise DaemonError(f"Privileged backend exited (code {proc.returncode}): {err}")
            time.sleep(0.15)
        raise DaemonError("Timed out waiting for NetUnblock backend daemon.")

    @staticmethod
    def _systemd_unit_exists() -> bool:
        return any(
            os.path.isfile(p)
            for p in (
                f"/etc/systemd/system/{SERVICE_NAME}",
                f"/usr/lib/systemd/system/{SERVICE_NAME}",
                f"/lib/systemd/system/{SERVICE_NAME}",
            )
        )

    def call(self, cmd: str, **kwargs: Any) -> Dict[str, Any]:
        payload = {"cmd": cmd, **kwargs}
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(10.0)
                s.connect(self.socket_path)
                s.sendall((json.dumps(payload) + "\n").encode("utf-8"))
                buf = bytearray()
                while True:
                    chunk = s.recv(4096)
                    if not chunk:
                        break
                    buf.extend(chunk)
                    if b"\n" in buf:
                        break
        except OSError as ex:
            raise DaemonError(f"Daemon connection error: {ex}") from ex

        if not buf:
            raise DaemonError("Empty response from NetUnblock daemon.")
        line = bytes(buf).splitlines()[0].decode("utf-8", errors="replace")
        resp = json.loads(line)
        return resp
