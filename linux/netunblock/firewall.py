"""Dual-stack IPv4/IPv6 NFQUEUE firewall management (nftables primary, iptables fallback)."""
import shutil
import subprocess
from typing import Callable, List, Optional, Tuple

from .modes import FWMARK, QUEUE_NUM, TCP_PORTS

NFT_TABLE = "netunblock"
IPT_OUT_CHAIN = "NETUNBLOCK_OUT"
IPT_IN_CHAIN = "NETUNBLOCK_IN"
IPT_RAW_CHAIN = "NETUNBLOCK_RAW"


def render_nft_ruleset(
    queue_num: int = QUEUE_NUM,
    fwmark: int = FWMARK,
    ports: Tuple[int, ...] = TCP_PORTS,
    include_synack: bool = True,
) -> str:
    """Render an atomic inet nftables ruleset matching zapret's conntrack-safe hooks."""
    port_set = ", ".join(str(p) for p in ports)
    lines = [
        f"table inet {NFT_TABLE} {{",
        "    chain predefrag {",
        "        type filter hook output priority -401; policy accept;",
        f"        meta mark & 0x{fwmark:x} != 0 notrack",
        "    }",
        "    chain postrouting {",
        "        type filter hook postrouting priority 99; policy accept;",
        '        oifname "lo" return',
        f"        meta mark & 0x{fwmark:x} != 0 return",
        f"        tcp dport {{ {port_set} }} ct original packets 1-9 queue num {queue_num} bypass",
        "    }",
        "    chain prerouting {",
        "        type filter hook prerouting priority -99; policy accept;",
        '        iifname "lo" return',
        "        icmp type time-exceeded ct state invalid drop",
        "        icmpv6 type time-exceeded ct state invalid drop",
    ]
    if include_synack:
        lines.append(
            f"        tcp sport {{ {port_set} }} tcp flags & (syn|ack) == (syn|ack) ct reply packets 1-3 queue num {queue_num} bypass"
        )
    lines.extend([
        "    }",
        "}",
    ])
    return "\n".join(lines) + "\n"


def render_iptables_commands(
    tool: str,
    queue_num: int = QUEUE_NUM,
    fwmark: int = FWMARK,
    ports: Tuple[int, ...] = TCP_PORTS,
    include_synack: bool = True,
) -> List[List[str]]:
    """Build iptables/ip6tables command list for conntrack-safe NFQUEUE diversion."""
    port_csv = ",".join(str(p) for p in ports)
    cmds: List[List[str]] = [
        [tool, "-t", "raw", "-N", IPT_RAW_CHAIN],
        [tool, "-t", "raw", "-F", IPT_RAW_CHAIN],
        [tool, "-t", "raw", "-A", IPT_RAW_CHAIN, "-m", "mark", "--mark", f"0x{fwmark:x}/0x{fwmark:x}", "-j", "NOTRACK"],
        [tool, "-t", "raw", "-I", "OUTPUT", "1", "-j", IPT_RAW_CHAIN],
        [tool, "-t", "mangle", "-N", IPT_OUT_CHAIN],
        [tool, "-t", "mangle", "-F", IPT_OUT_CHAIN],
        [tool, "-t", "mangle", "-A", IPT_OUT_CHAIN, "-o", "lo", "-j", "RETURN"],
        [tool, "-t", "mangle", "-A", IPT_OUT_CHAIN, "-m", "mark", "--mark", f"0x{fwmark:x}/0x{fwmark:x}", "-j", "RETURN"],
        [
            tool, "-t", "mangle", "-A", IPT_OUT_CHAIN,
            "-p", "tcp", "-m", "multiport", "--dports", port_csv,
            "-m", "connbytes", "--connbytes", "1:9", "--connbytes-mode", "packets", "--connbytes-dir", "original",
            "-j", "NFQUEUE", "--queue-num", str(queue_num), "--queue-bypass",
        ],
        [tool, "-t", "mangle", "-I", "POSTROUTING", "1", "-j", IPT_OUT_CHAIN],
    ]
    if include_synack:
        cmds.extend([
            [tool, "-t", "mangle", "-N", IPT_IN_CHAIN],
            [tool, "-t", "mangle", "-F", IPT_IN_CHAIN],
            [tool, "-t", "mangle", "-A", IPT_IN_CHAIN, "-i", "lo", "-j", "RETURN"],
            [
                tool, "-t", "mangle", "-A", IPT_IN_CHAIN,
                "-p", "tcp", "-m", "multiport", "--sports", port_csv,
                "--tcp-flags", "SYN,ACK", "SYN,ACK",
                "-m", "connbytes", "--connbytes", "1:3", "--connbytes-mode", "packets", "--connbytes-dir", "reply",
                "-j", "NFQUEUE", "--queue-num", str(queue_num), "--queue-bypass",
            ],
            [tool, "-t", "mangle", "-I", "PREROUTING", "1", "-j", IPT_IN_CHAIN],
        ])
    return cmds


class FirewallManager:
    """Applies and tears down NetUnblock NFQUEUE rules."""

    def __init__(self, logger: Optional[Callable[[str], None]] = None):
        self.log = logger or (lambda _msg: None)
        self.backend: Optional[str] = None

    @staticmethod
    def detect_backend() -> str:
        if shutil.which("nft"):
            return "nft"
        if shutil.which("iptables"):
            return "iptables"
        raise RuntimeError("Neither nftables (nft) nor iptables was found on this system.")

    def apply(self, include_synack: bool = True) -> str:
        """Apply NFQUEUE rules idempotently using nftables or iptables fallback."""
        self.teardown()
        backend = self.detect_backend()
        if backend == "nft":
            ruleset = render_nft_ruleset(include_synack=include_synack)
            res = subprocess.run(
                ["nft", "-f", "-"],
                input=ruleset,
                text=True,
                capture_output=True,
                check=False,
            )
            if res.returncode != 0:
                err = (res.stderr or res.stdout).strip()
                raise RuntimeError(f"nftables setup failed: {err}")
            self.backend = "nft"
            return "nftables (IPv4+IPv6)"

        tools = ["iptables"]
        if shutil.which("ip6tables"):
            tools.append("ip6tables")
        for tool in tools:
            for cmd in render_iptables_commands(tool, include_synack=include_synack):
                res = subprocess.run(cmd, text=True, capture_output=True, check=False)
                if res.returncode != 0 and "-N" not in cmd:
                    self._teardown_iptables(tool)
                    raise RuntimeError(f"{tool} setup failed: {(res.stderr or res.stdout).strip()}")
        self.backend = "iptables"
        return "+".join(tools)

    def teardown(self) -> None:
        """Remove all NetUnblock firewall rules cleanly without raising."""
        if shutil.which("nft"):
            subprocess.run(
                ["nft", "delete", "table", "inet", NFT_TABLE],
                capture_output=True,
                check=False,
            )
        for tool in ("iptables", "ip6tables"):
            if shutil.which(tool):
                self._teardown_iptables(tool)
        self.backend = None

    @staticmethod
    def _teardown_iptables(tool: str) -> None:
        cleanup_specs = (
            ("raw", "OUTPUT", IPT_RAW_CHAIN),
            ("mangle", "POSTROUTING", IPT_OUT_CHAIN),
            ("mangle", "OUTPUT", IPT_OUT_CHAIN),
            ("mangle", "PREROUTING", IPT_IN_CHAIN),
            ("mangle", "INPUT", IPT_IN_CHAIN),
        )
        for table, parent, chain in cleanup_specs:
            while True:
                r = subprocess.run(
                    [tool, "-t", table, "-D", parent, "-j", chain],
                    capture_output=True,
                    check=False,
                )
                if r.returncode != 0:
                    break
        for table, chain in (("raw", IPT_RAW_CHAIN), ("mangle", IPT_OUT_CHAIN), ("mangle", IPT_IN_CHAIN)):
            subprocess.run([tool, "-t", table, "-F", chain], capture_output=True, check=False)
            subprocess.run([tool, "-t", table, "-X", chain], capture_output=True, check=False)
