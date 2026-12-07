"""Privileged NetUnblock backend daemon (netunblockd) over Unix domain socket."""
import argparse
import collections
import datetime
import json
import os
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import find_engine
from .config import get_system_config_path, load_kv, save_kv
from .dns import DnsController, hosts_has_block, set_discord_hosts
from .firewall import FirewallManager
from .modes import DEFAULT_MODE, DISCORD_SUFFIXES, RIOT_SUFFIXES, build_engine_cmd, get_mode

DEFAULT_SOCKET_PATH = "/run/netunblock/daemon.sock"
SERVICE_NAME = "netunblock.service"
POLKIT_ACTION = "org.netunblock.control"


def _peer_creds(conn: socket.socket) -> Tuple[int, int, int]:
    """Return (pid, uid, gid) via SO_PEERCRED."""
    raw = conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
    return struct.unpack("3i", raw)


def _proc_start_time(pid: int) -> Optional[str]:
    try:
        with open(f"/proc/{pid}/stat", "r", encoding="utf-8") as f:
            data = f.read()
        after_comm = data.rsplit(")", 1)[1].split()
        # Field 22 (starttime) is index 19 after comm + state (field 3 -> index 0).
        return after_comm[19]
    except Exception:
        return None


def _check_polkit(pid: int, uid: int) -> bool:
    """Authorize non-root peer via Polkit (pkcheck), falling back gracefully if absent."""
    pkcheck = shutil.which("pkcheck")
    if not pkcheck:
        return True
    start_time = _proc_start_time(pid)
    proc_arg = f"{pid},{start_time},{uid}" if start_time else str(pid)
    res = subprocess.run(
        [pkcheck, "--action-id", POLKIT_ACTION, "--process", proc_arg, "--allow-user-interaction"],
        capture_output=True,
        text=True,
        check=False,
    )
    return res.returncode == 0


def _systemd_unit_installed() -> bool:
    return any(
        os.path.isfile(p)
        for p in (
            f"/etc/systemd/system/{SERVICE_NAME}",
            f"/usr/lib/systemd/system/{SERVICE_NAME}",
            f"/lib/systemd/system/{SERVICE_NAME}",
        )
    )


class NetUnblockDaemon:
    """Manages nu-engine process, NFQUEUE firewall rules, DNS fixes, and RPC state."""

    def __init__(
        self,
        socket_path: str = DEFAULT_SOCKET_PATH,
        session_mode: bool = False,
        owner_uid: Optional[int] = None,
        apply_autostart: bool = False,
        config_path: Optional[str] = None,
        engine_path: Optional[str] = None,
        mock_ops: bool = False,
    ):
        self.socket_path = socket_path
        self.session_mode = session_mode
        self.owner_uid = owner_uid
        self.config_path = config_path or get_system_config_path()
        self.engine_path = engine_path or find_engine()
        self.mock_ops = mock_ops

        self._lock = threading.RLock()
        self._logs: collections.deque[Tuple[int, str]] = collections.deque(maxlen=300)
        self._next_log_id = 1
        self._stop_event = threading.Event()
        self._srv_sock: Optional[socket.socket] = None
        self._proc: Optional[subprocess.Popen] = None
        self._intentional_stop = False

        self.fw = FirewallManager(logger=self.log)
        self.dns = DnsController(logger=self.log)

        self.settings: Dict[str, str] = load_kv(self.config_path)
        self.mode_idx = self._parse_mode(self.settings.get("mode", ""))
        self.discord_fix = self._init_discord_flag()
        self.riot_fix = self.settings.get("riotfix") == "1"
        self.autostart = self._detect_autostart()

        if os.path.isfile(self.engine_path):
            self.log("Ready.")
        else:
            self.log(f"ERROR: engine not found at {self.engine_path}")

        if apply_autostart:
            self._apply_boot_state()

    @staticmethod
    def _parse_mode(raw: str) -> int:
        try:
            idx = int(raw)
            if 0 <= idx <= 4:
                return idx
        except (TypeError, ValueError):
            pass
        return DEFAULT_MODE

    def _init_discord_flag(self) -> bool:
        val = self.settings.get("discordfix", "")
        if val in ("0", "1"):
            return val == "1"
        if self.mock_ops:
            return False
        return hosts_has_block()

    def _detect_autostart(self) -> bool:
        if self.mock_ops or not _systemd_unit_installed() or not shutil.which("systemctl"):
            return self.settings.get("autostart") == "1"
        r = subprocess.run(["systemctl", "is-enabled", SERVICE_NAME], capture_output=True, text=True, check=False)
        return r.returncode == 0 and r.stdout.strip() == "enabled"

    def _save(self) -> None:
        self.settings["mode"] = str(self.mode_idx)
        self.settings["discordfix"] = "1" if self.discord_fix else "0"
        self.settings["riotfix"] = "1" if self.riot_fix else "0"
        self.settings["autostart"] = "1" if self.autostart else "0"
        try:
            save_kv(self.config_path, self.settings)
        except OSError as ex:
            self.log(f"Could not save settings: {ex}")

    def log(self, msg: str) -> None:
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        line = f"{ts}  {msg}"
        with self._lock:
            self._logs.append((self._next_log_id, line))
            self._next_log_id += 1

    def _apply_boot_state(self) -> None:
        if self.discord_fix or self.riot_fix:
            try:
                self._apply_dns_fixes()
            except Exception as ex:
                self.log(f"DNS init error: {ex}")
        if self.autostart:
            try:
                self.start()
            except Exception as ex:
                self.log(f"Autostart bypass failed: {ex}")

    def is_running(self) -> bool:
        with self._lock:
            if self.mock_ops:
                return getattr(self, "_mock_running", False)
            return self._proc is not None and self._proc.poll() is None

    def status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "ok": True,
                "running": self.is_running(),
                "mode": self.mode_idx + 1,
                "mode_index": self.mode_idx,
                "autostart": self.autostart,
                "discord": self.discord_fix,
                "riot": self.riot_fix,
                "session": self.session_mode,
                "systemd_installed": _systemd_unit_installed(),
                "engine_exists": os.path.isfile(self.engine_path),
            }

    def get_logs(self, since: int = 0) -> Dict[str, Any]:
        with self._lock:
            items = [(lid, line) for lid, line in self._logs if lid > since]
            last = self._logs[-1][0] if self._logs else since
            return {"ok": True, "last": last, "lines": [line for _, line in items]}

    def start(self, mode_num: Optional[int] = None) -> Dict[str, Any]:
        with self._lock:
            if mode_num is not None:
                self.mode_idx = self._parse_mode(str(mode_num - 1))
                self._save()
            if self.is_running():
                return self.status()

            mode = get_mode(self.mode_idx)
            if self.mock_ops:
                self._mock_running = True
                self.log(f"Started (mock): {mode.name}")
                return self.status()

            if not os.path.isfile(self.engine_path):
                self.log(f"nu-engine missing at {self.engine_path}")
                return {"ok": False, "error": "nu-engine missing", **self.status()}

            self._kill_stray_engines()
            try:
                backend = self.fw.apply(include_synack=mode.needs_synack)
            except Exception as ex:
                self.log(f"Firewall setup failed: {ex}")
                return {"ok": False, "error": str(ex), **self.status()}

            cmd = build_engine_cmd(self.engine_path, self.mode_idx)
            self._intentional_stop = False
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                )
            except Exception as ex:
                self.fw.teardown()
                self.log(f"Engine start failed: {ex}")
                return {"ok": False, "error": str(ex), **self.status()}

            time.sleep(0.35)
            rc = proc.poll()
            if rc is not None:
                err = (proc.stderr.read() if proc.stderr else "").strip()
                self.fw.teardown()
                msg = f"Bypass engine exited (code {rc})" + (f": {err}" if err else "")
                self.log(msg)
                return {"ok": False, "error": msg, **self.status()}

            self._proc = proc
            t = threading.Thread(target=self._watch_engine, args=(proc,), daemon=True)
            t.start()
            self.log(f"Started {mode.name} via {backend}.")
            return self.status()

    def _watch_engine(self, proc: subprocess.Popen) -> None:
        err = ""
        try:
            _, err = proc.communicate()
        except Exception:
            pass
        with self._lock:
            if self._proc is proc:
                self._proc = None
                self.fw.teardown()
                if not self._intentional_stop:
                    msg = f"Bypass engine exited unexpectedly (code {proc.returncode})"
                    if err and err.strip():
                        msg += f": {err.strip().splitlines()[-1]}"
                    self.log(msg)

    def stop(self) -> Dict[str, Any]:
        with self._lock:
            if self.mock_ops:
                self._mock_running = False
                self.log("Stopped.")
                return self.status()

            self._intentional_stop = True
            proc = self._proc
            self._proc = None
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)
            self.fw.teardown()
            self._kill_stray_engines()
            self.log("Stopped.")
            return self.status()

    @staticmethod
    def _kill_stray_engines() -> None:
        if shutil.which("pkill"):
            subprocess.run(["pkill", "-x", "nu-engine"], capture_output=True, check=False)

    def set_mode(self, mode_num: int) -> Dict[str, Any]:
        with self._lock:
            if not (1 <= mode_num <= 5):
                return {"ok": False, "error": "Mode must be between 1 and 5."}
            was_running = self.is_running()
            self.mode_idx = mode_num - 1
            self._save()
            mode = get_mode(self.mode_idx)
            self.log(f"Mode: {mode.name}")
            if was_running:
                self.stop()
                return self.start()
            return self.status()

    def _redirect_suffixes(self) -> List[str]:
        suffixes: List[str] = []
        if self.discord_fix:
            suffixes.extend(DISCORD_SUFFIXES)
        if self.riot_fix:
            suffixes.extend(RIOT_SUFFIXES)
        return suffixes

    def _apply_dns_fixes(self) -> None:
        if self.mock_ops:
            return
        set_discord_hosts(self.discord_fix)
        suffixes = self._redirect_suffixes()
        if suffixes:
            self.dns.enable(suffixes)
        else:
            self.dns.disable()

    def set_discord(self, on: bool) -> Dict[str, Any]:
        with self._lock:
            self.discord_fix = bool(on)
            self._save()
            try:
                self._apply_dns_fixes()
            except Exception as ex:
                self.log(f"Discord fix failed: {ex}")
                return {"ok": False, "error": str(ex), **self.status()}
            self.log(
                "Discord fix ON (text, updates and voice). Restart Discord if it is open."
                if self.discord_fix
                else "Discord fix OFF."
            )
            return self.status()

    def set_riot(self, on: bool) -> Dict[str, Any]:
        with self._lock:
            self.riot_fix = bool(on)
            self._save()
            try:
                self._apply_dns_fixes()
            except Exception as ex:
                self.log(f"Riot CDN fix failed: {ex}")
                return {"ok": False, "error": str(ex), **self.status()}
            self.log("Riot CDN fix ON." if self.riot_fix else "Riot CDN fix OFF.")
            return self.status()

    def set_autostart(self, on: bool) -> Dict[str, Any]:
        with self._lock:
            if self.mock_ops:
                self.autostart = bool(on)
                self._save()
                return self.status()
            if not _systemd_unit_installed():
                self.autostart = False
                self._save()
                msg = "Auto-start requires installing NetUnblock (run sudo ./install.sh or install the .rpm/.deb package)."
                self.log(msg)
                return {"ok": False, "error": msg, **self.status()}
            action = "enable" if on else "disable"
            r = subprocess.run(["systemctl", action, SERVICE_NAME], capture_output=True, text=True, check=False)
            if r.returncode != 0:
                err = (r.stderr or r.stdout).strip()
                self.log(f"systemctl {action} failed: {err}")
                return {"ok": False, "error": err, **self.status()}
            self.autostart = bool(on)
            self._save()
            self.log("Auto-start ON (bypass starts at boot)." if on else "Auto-start OFF.")
            return self.status()

    def shutdown(self, cleanup_dns: bool = True) -> Dict[str, Any]:
        with self._lock:
            if self.is_running():
                self.stop()
            if cleanup_dns and not self.mock_ops:
                try:
                    self.dns.disable()
                    if self.session_mode:
                        set_discord_hosts(False)
                except Exception as ex:
                    self.log(f"DNS cleanup warning: {ex}")
            self._stop_event.set()
            return {"ok": True}

    def _is_peer_authorized(self, conn: socket.socket) -> bool:
        if self.mock_ops:
            return True
        pid, uid, _gid = _peer_creds(conn)
        if uid == 0:
            return True
        if self.session_mode and self.owner_uid is not None:
            return uid == self.owner_uid
        return _check_polkit(pid, uid)

    def handle_request(self, req: Dict[str, Any]) -> Dict[str, Any]:
        cmd = req.get("cmd")
        if cmd == "status":
            return self.status()
        if cmd == "logs":
            return self.get_logs(int(req.get("since", 0)))
        if cmd == "start":
            return self.start(req.get("mode"))
        if cmd == "stop":
            return self.stop()
        if cmd == "set_mode":
            return self.set_mode(int(req.get("mode", 5)))
        if cmd == "set_discord":
            return self.set_discord(bool(req.get("value", False)))
        if cmd == "set_riot":
            return self.set_riot(bool(req.get("value", False)))
        if cmd == "set_autostart":
            return self.set_autostart(bool(req.get("value", False)))
        if cmd == "shutdown":
            return self.shutdown(cleanup_dns=bool(req.get("cleanup_dns", True)))
        return {"ok": False, "error": f"Unknown command: {cmd}"}

    def serve_forever(self) -> None:
        sock_dir = os.path.dirname(os.path.abspath(self.socket_path))
        os.makedirs(sock_dir, mode=0o755, exist_ok=True)
        if os.path.exists(self.socket_path):
            try:
                os.unlink(self.socket_path)
            except OSError:
                pass

        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(self.socket_path)
        os.chmod(self.socket_path, 0o666)
        srv.listen(16)
        srv.settimeout(0.5)
        self._srv_sock = srv

        try:
            while not self._stop_event.is_set():
                try:
                    conn, _ = srv.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                t = threading.Thread(target=self._serve_client, args=(conn,), daemon=True)
                t.start()
        finally:
            self._cleanup_server()

    def _serve_client(self, conn: socket.socket) -> None:
        with conn:
            if not self._is_peer_authorized(conn):
                try:
                    conn.sendall(b'{"ok":false,"error":"Unauthorized"}\n')
                except OSError:
                    pass
                return
            try:
                f = conn.makefile("r", encoding="utf-8", errors="replace")
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        req = json.loads(line)
                    except json.JSONDecodeError:
                        resp: Dict[str, Any] = {"ok": False, "error": "Invalid JSON"}
                    else:
                        resp = self.handle_request(req)
                    conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                    if req_cmd_is_shutdown(line):
                        break
            except OSError:
                pass

    def _cleanup_server(self) -> None:
        if self._srv_sock is not None:
            try:
                self._srv_sock.close()
            except OSError:
                pass
            self._srv_sock = None
        if os.path.exists(self.socket_path):
            try:
                os.unlink(self.socket_path)
            except OSError:
                pass


def req_cmd_is_shutdown(raw: str) -> bool:
    return '"shutdown"' in raw


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="netunblockd", description="NetUnblock privileged daemon")
    parser.add_argument("--socket", default=DEFAULT_SOCKET_PATH)
    parser.add_argument("--systemd", action="store_true", help="Run as systemd boot service")
    parser.add_argument("--session", action="store_true", help="Run as single-session portable daemon")
    parser.add_argument("--owner-uid", type=int, default=None, help="Allowed user UID for --session mode")
    args = parser.parse_args(argv)

    if os.geteuid() != 0:
        print("netunblockd must run as root.", file=sys.stderr)
        return 1

    daemon = NetUnblockDaemon(
        socket_path=args.socket,
        session_mode=args.session,
        owner_uid=args.owner_uid,
        apply_autostart=args.systemd,
    )

    def _handle_sig(_signum, _frame):
        daemon.shutdown(cleanup_dns=True)

    signal.signal(signal.SIGTERM, _handle_sig)
    signal.signal(signal.SIGINT, _handle_sig)
    daemon.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
