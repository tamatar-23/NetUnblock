"""Automated unit and integration tests for NetUnblock Linux port."""
import os
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import unittest

LINUX_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(LINUX_DIR)
if LINUX_DIR not in sys.path:
    sys.path.insert(0, LINUX_DIR)

from netunblock import find_engine, find_ui_html
from netunblock.client import DaemonClient
from netunblock.config import load_donate, load_kv, save_kv
from netunblock.daemon import NetUnblockDaemon
from netunblock.dns import RedirectDns, apply_hosts_block, remove_hosts_block
from netunblock.firewall import render_iptables_commands, render_nft_ruleset
from netunblock.modes import DEFAULT_MODE, DISCORD_IP, DISCORD_SUFFIXES, MODES, RIOT_SUFFIXES, build_engine_cmd


def _build_dns_query(txid: int, domain: str, qtype: int) -> bytes:
    header = struct.pack(">HHHHHH", txid, 0x0100, 1, 0, 0, 0)
    qname = bytearray()
    for label in domain.split("."):
        b = label.encode("ascii")
        qname.append(len(b))
        qname.extend(b)
    qname.append(0)
    return header + bytes(qname) + struct.pack(">HH", qtype, 1)


class ModeAndEngineTests(unittest.TestCase):
    def test_default_mode_is_mode_5(self):
        self.assertEqual(DEFAULT_MODE, 4)
        self.assertEqual(MODES[DEFAULT_MODE].number, 5)
        self.assertEqual(len(MODES), 5)

    def test_all_modes_dry_run_against_nu_engine(self):
        engine = find_engine()
        if not os.path.isfile(engine):
            self.skipTest(f"nu-engine not built at {engine}")
        for mode in MODES:
            cmd = build_engine_cmd(engine, mode.index)
            res = subprocess.run([cmd[0], "--dry-run", *cmd[1:]], capture_output=True, text=True, check=False)
            self.assertEqual(res.returncode, 0, f"{mode.name} failed: {res.stdout} {res.stderr}")


class FirewallTests(unittest.TestCase):
    def test_nft_ruleset_contains_bypass_and_fwmark(self):
        ruleset = render_nft_ruleset(include_synack=True)
        self.assertIn("table inet netunblock", ruleset)
        self.assertIn("chain predefrag", ruleset)
        self.assertIn("meta mark & 0x40000000 != 0 notrack", ruleset)
        self.assertIn("chain postrouting", ruleset)
        self.assertIn("queue num 200 bypass", ruleset)
        self.assertIn("chain prerouting", ruleset)
        self.assertIn("icmp type time-exceeded ct state invalid drop", ruleset)
        self.assertIn("tcp flags & (syn|ack)", ruleset)

        ruleset_no_in = render_nft_ruleset(include_synack=False)
        self.assertIn("chain prerouting", ruleset_no_in)
        self.assertNotIn("tcp flags & (syn|ack)", ruleset_no_in)

    def test_iptables_commands(self):
        cmds = render_iptables_commands("iptables", include_synack=True)
        flat = [" ".join(c) for c in cmds]
        self.assertTrue(any("-t raw" in s and "NOTRACK" in s for s in flat))
        self.assertTrue(any("POSTROUTING" in s and "NETUNBLOCK_OUT" in s for s in flat))
        self.assertTrue(any("NETUNBLOCK_OUT" in s and "--queue-bypass" in s for s in flat))
        self.assertTrue(any("PREROUTING" in s and "NETUNBLOCK_IN" in s for s in flat))


class DnsAndHostsTests(unittest.TestCase):
    def test_hosts_block_roundtrip_and_idempotency(self):
        base = "127.0.0.1 localhost\n::1 localhost\n"
        added = apply_hosts_block(base, True)
        self.assertIn("104.16.0.1 gateway.discord.gg", added)
        self.assertIn("127.0.0.1 localhost", added)

        added_again = apply_hosts_block(added, True)
        self.assertEqual(added, added_again)

        removed = remove_hosts_block(added)
        self.assertEqual(removed.strip(), base.strip())

    def test_redirect_dns_answers_and_forwarding(self):
        # Spin up a tiny mock upstream UDP server returning 93.184.216.34 for forwarded queries.
        upstream_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        upstream_sock.bind(("127.0.0.1", 0))
        upstream_port = upstream_sock.getsockname()[1]
        stop_up = threading.Event()

        def upstream_loop():
            upstream_sock.settimeout(0.2)
            while not stop_up.is_set():
                try:
                    pkt, addr = upstream_sock.recvfrom(4096)
                except socket.timeout:
                    continue
                except OSError:
                    break
                # Echo minimal A record for 93.184.216.34
                resp = bytearray(pkt[:2] + b"\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00" + pkt[12:])
                resp.extend(b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04")
                resp.extend(socket.inet_aton("93.184.216.34"))
                upstream_sock.sendto(bytes(resp), addr)

        up_thread = threading.Thread(target=upstream_loop, daemon=True)
        up_thread.start()

        dns = RedirectDns(
            ip=DISCORD_IP,
            upstream_ips=[("127.0.0.1", upstream_port)],
            bind_ip="127.0.0.1",
            port=0,
        )
        dns.set_suffixes(DISCORD_SUFFIXES)
        self.assertTrue(dns.start())

        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as cli:
                cli.settimeout(3.0)
                target = ("127.0.0.1", dns.bound_port)

                # 1. Discord A -> 104.16.0.1
                cli.sendto(_build_dns_query(0x1111, "gateway.discord.gg", 1), target)
                resp, _ = cli.recvfrom(4096)
                self.assertEqual(resp[:2], b"\x11\x11")
                self.assertEqual(resp[-4:], socket.inet_aton(DISCORD_IP))

                # 2. Discord AAAA -> empty NOERROR (ancount == 0)
                cli.sendto(_build_dns_query(0x2222, "gateway.discord.gg", 28), target)
                resp, _ = cli.recvfrom(4096)
                self.assertEqual(resp[:2], b"\x22\x22")
                ancount = struct.unpack(">H", resp[6:8])[0]
                self.assertEqual(ancount, 0)

                # 3. Unmatched domain -> forwarded to mock upstream (93.184.216.34)
                cli.sendto(_build_dns_query(0x3333, "example.com", 1), target)
                resp, _ = cli.recvfrom(4096)
                self.assertEqual(resp[:2], b"\x33\x33")
                self.assertEqual(resp[-4:], socket.inet_aton("93.184.216.34"))

                # 4. Toggle Riot suffix dynamically
                dns.set_suffixes(DISCORD_SUFFIXES + RIOT_SUFFIXES)
                cli.sendto(_build_dns_query(0x4444, "dl.riotcdn.net", 1), target)
                resp, _ = cli.recvfrom(4096)
                self.assertEqual(resp[-4:], socket.inet_aton(DISCORD_IP))
        finally:
            dns.stop()
            stop_up.set()
            upstream_sock.close()

    def test_redirect_dns_rapid_stop_restart_reuses_port(self):
        dns = RedirectDns(ip=DISCORD_IP, upstream_ips=[], bind_ip="127.0.0.1", port=0)
        self.assertTrue(dns.start())
        port = dns.bound_port
        dns.stop()
        dns2 = RedirectDns(ip=DISCORD_IP, upstream_ips=[], bind_ip="127.0.0.1", port=port)
        self.assertTrue(dns2.start())
        dns2.stop()


class ConfigAndDaemonTests(unittest.TestCase):
    def test_kv_persistence_and_legacy_format(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = os.path.join(d, "settings.conf")
            save_kv(cfg, {"mode": "2", "discordfix": "1"})
            loaded = load_kv(cfg)
            self.assertEqual(loaded, {"mode": "2", "discordfix": "1"})

            legacy = os.path.join(d, "legacy.txt")
            with open(legacy, "w", encoding="utf-8") as f:
                f.write("3\n")
            self.assertEqual(load_kv(legacy), {"mode": "3"})

        donate = load_donate()
        self.assertIn("upi_id", donate)
        self.assertIn("international", donate)

    def test_daemon_rpc_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            sock_path = os.path.join(d, "daemon.sock")
            cfg_path = os.path.join(d, "settings.conf")
            daemon = NetUnblockDaemon(
                socket_path=sock_path,
                session_mode=True,
                owner_uid=os.getuid(),
                config_path=cfg_path,
                mock_ops=True,
            )
            t = threading.Thread(target=daemon.serve_forever, daemon=True)
            t.start()

            client = DaemonClient(socket_path=sock_path)
            st = client._wait_ready(timeout=3.0)
            self.assertFalse(st["running"])
            self.assertEqual(st["mode"], 5)

            st = client.call("set_mode", mode=2)
            self.assertEqual(st["mode"], 2)

            st = client.call("start")
            self.assertTrue(st["running"])

            st = client.call("set_discord", value=True)
            self.assertTrue(st["discord"])

            st = client.call("set_riot", value=True)
            self.assertTrue(st["riot"])

            logs = client.call("logs", since=0)
            self.assertTrue(len(logs["lines"]) >= 2)

            st = client.call("stop")
            self.assertFalse(st["running"])

            res = client.call("shutdown", cleanup_dns=False)
            self.assertTrue(res["ok"])
            t.join(timeout=2.0)


class UiBridgeTests(unittest.TestCase):
    def test_index_html_has_webkit_bridge_and_linux_labels(self):
        ui = find_ui_html()
        self.assertTrue(os.path.isfile(ui))
        with open(ui, "r", encoding="utf-8") as f:
            html = f.read()
        self.assertIn("webkit.messageHandlers.netunblock", html)
        self.assertIn('data-theme="dark"', html)
        self.assertIn('data-theme="light"', html)
        self.assertIn("Start with Linux", html)
        self.assertIn("Riot CDN fix", html)


if __name__ == "__main__":
    unittest.main()
