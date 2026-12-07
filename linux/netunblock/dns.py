"""Discord/Riot /etc/hosts management, local UDP DNS redirector, and systemd-resolved split-DNS."""
import concurrent.futures
import os
import select
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from typing import Callable, Iterable, List, Optional, Sequence, Tuple

from .modes import DISCORD_HOSTS, DISCORD_IP, HOSTS_BEGIN, HOSTS_END

DUMMY_LINK = "netunblock-dns"
DUMMY_IP = "169.254.254.1"
RESOLV_PATH = "/etc/resolv.conf"
RESOLV_BACKUP_PATH = "/etc/netunblock/resolv.conf.bak"


def remove_hosts_block(text: str) -> str:
    """Remove the managed NetUnblock block from hosts text."""
    start = text.find(HOSTS_BEGIN)
    if start < 0:
        return text
    end = text.find(HOSTS_END, start)
    end = len(text) if end < 0 else end + len(HOSTS_END)
    before = text[:start].rstrip("\r\n")
    after = text[end:].lstrip("\r\n")
    if before and after:
        return f"{before}\n{after}\n"
    if before:
        return f"{before}\n"
    if after:
        return f"{after}\n"
    return ""


def apply_hosts_block(
    text: str,
    enable: bool,
    ip: str = DISCORD_IP,
    hosts: Sequence[str] = DISCORD_HOSTS,
) -> str:
    """Return hosts file content with the managed Discord block added or removed."""
    cleaned = remove_hosts_block(text)
    if not enable:
        return cleaned
    lines = [cleaned.rstrip("\r\n")] if cleaned.strip() else []
    if lines:
        lines.append("")
    lines.append(HOSTS_BEGIN)
    for host in hosts:
        lines.append(f"{ip} {host}")
    lines.append(HOSTS_END)
    return "\n".join(lines) + "\n"


def hosts_has_block(hosts_path: str = "/etc/hosts") -> bool:
    """Return True if hosts_path currently contains the managed NetUnblock block."""
    try:
        with open(hosts_path, "r", encoding="utf-8", errors="replace") as f:
            return HOSTS_BEGIN in f.read()
    except OSError:
        return False


def set_discord_hosts(enable: bool, hosts_path: str = "/etc/hosts") -> None:
    """Atomically update /etc/hosts with Discord static entries."""
    existing = ""
    if os.path.isfile(hosts_path):
        with open(hosts_path, "r", encoding="utf-8", errors="replace") as f:
            existing = f.read()
    updated = apply_hosts_block(existing, enable)
    if updated == existing:
        return
    parent = os.path.dirname(os.path.abspath(hosts_path))
    fd, tmp = tempfile.mkstemp(prefix=".nu-hosts-", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(updated)
        os.chmod(tmp, 0o644)
        os.replace(tmp, hosts_path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def parse_dns_query(pkt: bytes) -> Tuple[Optional[str], int, int]:
    """Parse question name, qtype, and question end offset from a DNS UDP packet."""
    if len(pkt) < 17:
        return None, 0, 0
    labels: List[str] = []
    off = 12
    while off < len(pkt) and pkt[off] != 0:
        length = pkt[off]
        if length > 63 or off + 1 + length > len(pkt):
            return None, 0, 0
        labels.append(pkt[off + 1 : off + 1 + length].decode("ascii", errors="replace"))
        off += 1 + length
    off += 1
    if off + 4 > len(pkt):
        return None, 0, 0
    qtype = (pkt[off] << 8) | pkt[off + 1]
    qend = off + 4
    return ".".join(labels).lower(), qtype, qend


def is_matching_domain(name: str, suffixes: Iterable[str]) -> bool:
    """Return True if name equals or is a subdomain of any suffix."""
    for s in suffixes:
        s = s.lstrip(".").lower()
        if name == s or name.endswith("." + s):
            return True
    return False


def build_dns_answer(pkt: bytes, qend: int, qtype: int, ip_bytes: bytes) -> bytes:
    """Build a minimal DNS response: A -> ip_bytes (TTL 60), others -> empty NOERROR."""
    is_a = qtype == 1
    out = bytearray()
    out.extend(pkt[:2])
    out.extend(b"\x81\x80")
    out.extend(bytes((0, 1, 0, 1 if is_a else 0, 0, 0, 0, 0)))
    out.extend(pkt[12:qend])
    if is_a:
        out.extend(bytes((0xC0, 0x0C, 0, 1, 0, 1, 0, 0, 0, 60, 0, 4)))
        out.extend(ip_bytes)
    return bytes(out)


class RedirectDns:
    """Small UDP DNS server returning DISCORD_IP for matched suffixes and forwarding the rest."""

    def __init__(
        self,
        ip: str = DISCORD_IP,
        upstream_ips: Sequence[Tuple[str, int]] = (("8.8.8.8", 53), ("1.1.1.1", 53)),
        bind_ip: str = DUMMY_IP,
        port: int = 53,
        logger: Optional[Callable[[str], None]] = None,
    ):
        self.ip_bytes = socket.inet_aton(ip)
        self.upstreams: List[Tuple[str, int]] = [
            (u, 53) if isinstance(u, str) else (str(u[0]), int(u[1]))
            for u in upstream_ips
        ]
        self.bind_ip = bind_ip
        self.port = port
        self.bound_port = port
        self.log = logger or (lambda _msg: None)
        self._suffixes: Tuple[str, ...] = ()
        self._lock = threading.Lock()
        self._sock: Optional[socket.socket] = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._pool: Optional[concurrent.futures.ThreadPoolExecutor] = None

    @property
    def running(self) -> bool:
        return self._running

    def set_suffixes(self, suffixes: Sequence[str]) -> None:
        with self._lock:
            self._suffixes = tuple(suffixes)

    def start(self) -> bool:
        if self._running:
            return True
        last_err: Optional[OSError] = None
        sock: Optional[socket.socket] = None
        for attempt in range(3):
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((self.bind_ip, self.port))
                self.bound_port = sock.getsockname()[1]
                last_err = None
                break
            except OSError as ex:
                last_err = ex
                sock.close()
                sock = None
                if attempt < 2:
                    time.sleep(0.15)
        if last_err is not None or sock is None:
            self.log(f"Redirect DNS could not bind {self.bind_ip}:{self.port}: {last_err}")
            return False
        self._sock = sock
        self._running = True
        self._pool = concurrent.futures.ThreadPoolExecutor(max_workers=16, thread_name_prefix="nu-dns")
        self._thread = threading.Thread(target=self._loop, daemon=True, name="RedirectDns")
        self._thread.start()
        return True

    def stop(self) -> None:
        self._running = False
        sock = self._sock
        self._sock = None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        thread = self._thread
        self._thread = None
        if thread is not None and thread.is_alive():
            thread.join(timeout=1.0)
        if self._pool is not None:
            self._pool.shutdown(wait=False)
            self._pool = None

    def _loop(self) -> None:
        while self._running and self._sock is not None:
            try:
                pkt, client = self._sock.recvfrom(4096)
            except OSError:
                if self._running:
                    continue
                break
            pool = self._pool
            if pool is not None:
                try:
                    pool.submit(self._handle, pkt, client)
                except RuntimeError:
                    break

    def _handle(self, pkt: bytes, client: Tuple[str, int]) -> None:
        sock = self._sock
        if sock is None:
            return
        try:
            name, qtype, qend = parse_dns_query(pkt)
            with self._lock:
                suffixes = self._suffixes
            if name and is_matching_domain(name, suffixes):
                sock.sendto(build_dns_answer(pkt, qend, qtype, self.ip_bytes), client)
                return
        except OSError:
            return
        except Exception:
            pass

        if not self.upstreams:
            return
        upstream_ips = {u[0] for u in self.upstreams}
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as up_sock:
            up_sock.bind(("0.0.0.0", 0))
            for _attempt in range(2):
                for up in self.upstreams:
                    try:
                        up_sock.sendto(pkt, up)
                    except OSError:
                        pass
                deadline = time.monotonic() + 2.0
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    rlist, _, _ = select.select([up_sock], [], [], remaining)
                    if not rlist:
                        break
                    try:
                        resp, addr = up_sock.recvfrom(4096)
                    except OSError:
                        continue
                    if len(resp) < 12 or resp[:2] != pkt[:2]:
                        continue
                    if addr[0] not in upstream_ips:
                        continue
                    try:
                        sock.sendto(resp, client)
                    except OSError:
                        pass
                    return


def _read_resolv_nameservers(path: str = RESOLV_PATH) -> List[str]:
    servers: List[str] = []
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) >= 2 and parts[0] == "nameserver":
                    ip = parts[1]
                    if not ip.startswith("127.") and ":" not in ip and ip not in servers:
                        servers.append(ip)
    except OSError:
        pass
    return servers


class DnsController:
    """Manages split-DNS on systemd-resolved or /etc/resolv.conf fallback."""

    def __init__(self, logger: Optional[Callable[[str], None]] = None):
        self.log = logger or (lambda _msg: None)
        self.server: Optional[RedirectDns] = None
        self.mode: Optional[str] = None

    @staticmethod
    def uses_systemd_resolved() -> bool:
        if not shutil.which("resolvectl") or not shutil.which("systemctl"):
            return False
        r = subprocess.run(
            ["systemctl", "is-active", "systemd-resolved"],
            capture_output=True,
            text=True,
            check=False,
        )
        return r.returncode == 0 and r.stdout.strip() == "active"

    def enable(self, suffixes: Sequence[str]) -> None:
        if not suffixes:
            self.disable()
            return
        if self.uses_systemd_resolved():
            self._enable_resolved(suffixes)
        else:
            self._enable_resolv_conf(suffixes)

    def _enable_resolved(self, suffixes: Sequence[str]) -> None:
        if self.mode == "resolvconf":
            self._disable_resolv_conf()
        # Create dedicated dummy link for split-DNS so physical interfaces remain untouched.
        r = subprocess.run(["ip", "link", "show", "dev", DUMMY_LINK], capture_output=True, check=False)
        if r.returncode != 0:
            subprocess.run(["ip", "link", "add", DUMMY_LINK, "type", "dummy"], check=True, capture_output=True)
        subprocess.run(["ip", "addr", "replace", f"{DUMMY_IP}/32", "dev", DUMMY_LINK], check=True, capture_output=True)
        subprocess.run(["ip", "link", "set", DUMMY_LINK, "up"], check=True, capture_output=True)

        if self.server is None or not self.server.running:
            self.server = RedirectDns(
                ip=DISCORD_IP,
                upstream_ips=[("8.8.8.8", 53), ("1.1.1.1", 53)],
                bind_ip=DUMMY_IP,
                port=53,
                logger=self.log,
            )
            self.server.set_suffixes(suffixes)
            if not self.server.start():
                raise RuntimeError("Failed to bind local split-DNS server.")
        else:
            self.server.set_suffixes(suffixes)

        domains = [f"~{s.lstrip('.')}" for s in suffixes]
        subprocess.run(["resolvectl", "dns", DUMMY_LINK, DUMMY_IP], check=True, capture_output=True)
        subprocess.run(["resolvectl", "domain", DUMMY_LINK, *domains], check=True, capture_output=True)
        subprocess.run(["resolvectl", "default-route", DUMMY_LINK, "false"], check=True, capture_output=True)
        subprocess.run(["resolvectl", "flush-caches"], check=False, capture_output=True)
        self.mode = "resolved"
        self.log(f"Split-DNS active via systemd-resolved ({len(suffixes)} domain suffix(es)).")

    def _enable_resolv_conf(self, suffixes: Sequence[str]) -> None:
        if self.mode == "resolved":
            self._disable_resolved()
        existing = _read_resolv_nameservers(RESOLV_PATH)
        upstreams = list(existing)
        for fallback in ("8.8.8.8", "1.1.1.1"):
            if fallback not in upstreams:
                upstreams.append(fallback)

        if not os.path.isfile(RESOLV_BACKUP_PATH) and os.path.exists(RESOLV_PATH):
            os.makedirs(os.path.dirname(RESOLV_BACKUP_PATH), exist_ok=True)
            with open(RESOLV_PATH, "r", encoding="utf-8", errors="replace") as f:
                bak = f.read()
            with open(RESOLV_BACKUP_PATH, "w", encoding="utf-8") as f:
                f.write(bak)

        if self.server is None or not self.server.running:
            self.server = RedirectDns(
                ip=DISCORD_IP,
                upstream_ips=[(ip, 53) for ip in upstreams],
                bind_ip="127.0.0.1",
                port=53,
                logger=self.log,
            )
            self.server.set_suffixes(suffixes)
            if not self.server.start():
                raise RuntimeError("Failed to bind fallback DNS server on 127.0.0.1:53.")
        else:
            self.server.set_suffixes(suffixes)

        backup_ns = existing[0] if existing else "8.8.8.8"
        content = f"# Managed by NetUnblock\nnameserver 127.0.0.1\nnameserver {backup_ns}\n"
        parent = os.path.dirname(RESOLV_PATH)
        fd, tmp = tempfile.mkstemp(prefix=".nu-resolv-", dir=parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(content)
            os.chmod(tmp, 0o644)
            os.replace(tmp, RESOLV_PATH)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        self.mode = "resolvconf"
        self.log(f"Redirect DNS active on 127.0.0.1:53 ({len(suffixes)} domain suffix(es)).")

    def disable(self) -> None:
        had_state = self.server is not None or self.mode is not None
        if self.server is not None:
            self.server.stop()
            self.server = None
        self._disable_resolved()
        self._disable_resolv_conf()
        self.mode = None
        if had_state:
            self.log("Network DNS restored to normal.")

    @staticmethod
    def _disable_resolved() -> None:
        if shutil.which("ip"):
            r = subprocess.run(["ip", "link", "show", "dev", DUMMY_LINK], capture_output=True, check=False)
            if r.returncode == 0:
                subprocess.run(["ip", "link", "del", DUMMY_LINK], capture_output=True, check=False)
        if shutil.which("resolvectl"):
            subprocess.run(["resolvectl", "flush-caches"], capture_output=True, check=False)

    @staticmethod
    def _disable_resolv_conf() -> None:
        if os.path.isfile(RESOLV_BACKUP_PATH):
            try:
                with open(RESOLV_BACKUP_PATH, "r", encoding="utf-8", errors="replace") as f:
                    bak = f.read()
                parent = os.path.dirname(RESOLV_PATH)
                fd, tmp = tempfile.mkstemp(prefix=".nu-resolv-", dir=parent)
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(bak)
                os.chmod(tmp, 0o644)
                os.replace(tmp, RESOLV_PATH)
                os.unlink(RESOLV_BACKUP_PATH)
            except OSError:
                pass
