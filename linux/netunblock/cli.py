"""Unified CLI + GUI launcher for NetUnblock on Linux."""
import argparse
import sys
from typing import List, Optional

from . import VERSION
from .client import DaemonClient, DaemonError
from .modes import get_mode
from .tester import test_sites


def _parse_bool(val: str) -> bool:
    low = val.lower()
    if low in ("on", "1", "true", "yes", "enable"):
        return True
    if low in ("off", "0", "false", "no", "disable"):
        return False
    raise argparse.ArgumentTypeError(f"Expected on/off, got: {val}")


def _print_status(st: dict) -> None:
    mode = get_mode(int(st.get("mode", 5)) - 1)
    state = "ON" if st.get("running") else "OFF"
    print(f"Status:     {state}")
    print(f"Mode:       {mode.name}")
    print(f"Auto-start: {'ON' if st.get('autostart') else 'OFF'}")
    print(f"Discord:    {'ON' if st.get('discord') else 'OFF'}")
    print(f"Riot CDN:   {'ON' if st.get('riot') else 'OFF'}")


def main(argv: Optional[List[str]] = None) -> int:
    args_list = list(sys.argv[1:] if argv is None else argv)

    # Default or `gui`: launch the graphical window without importing GTK for CLI-only calls.
    if not args_list or args_list[0] == "gui" or args_list[0] == "--tray":
        tray = "--tray" in args_list
        from .gui import main as gui_main

        return gui_main(start_tray=tray)

    parser = argparse.ArgumentParser(prog="netunblock", description="NetUnblock DPI bypass for Linux")
    parser.add_argument("--version", action="version", version=f"NetUnblock {VERSION}")
    sub = parser.add_subparsers(dest="cmd")

    p_start = sub.add_parser("start", help="Start DPI bypass")
    p_start.add_argument("--mode", type=int, choices=range(1, 6), default=None, help="Bypass mode (1-5)")
    sub.add_parser("stop", help="Stop DPI bypass")
    sub.add_parser("status", help="Show current status")

    p_mode = sub.add_parser("mode", help="Set bypass mode (1-5)")
    p_mode.add_argument("number", type=int, choices=range(1, 6))

    p_disc = sub.add_parser("discord", help="Toggle Discord fix")
    p_disc.add_argument("state", type=_parse_bool)

    p_riot = sub.add_parser("riot", help="Toggle Riot CDN fix")
    p_riot.add_argument("state", type=_parse_bool)

    p_auto = sub.add_parser("autostart", help="Toggle boot auto-start")
    p_auto.add_argument("state", type=_parse_bool)

    sub.add_parser("test", help="Test reachability of blocked sites")
    sub.add_parser("logs", help="Show daemon activity logs")

    ns = parser.parse_args(args_list)
    if ns.cmd == "test":
        test_sites(callback=print)
        return 0

    client = DaemonClient()
    try:
        if ns.cmd == "status":
            st = client.ping()
            if st is None:
                print("Status:    OFF (backend not running)")
                return 0
            _print_status(st)
            return 0

        if ns.cmd == "logs":
            st = client.ping()
            if st is None:
                print("Backend daemon is not running.")
                return 0
            resp = client.call("logs", since=0)
            for line in resp.get("lines") or []:
                print(line)
            return 0

        client.ensure_daemon()
        if ns.cmd == "start":
            resp = client.call("start", mode=ns.mode)
        elif ns.cmd == "stop":
            resp = client.call("stop")
        elif ns.cmd == "mode":
            resp = client.call("set_mode", mode=ns.number)
        elif ns.cmd == "discord":
            resp = client.call("set_discord", value=ns.state)
        elif ns.cmd == "riot":
            resp = client.call("set_riot", value=ns.state)
        elif ns.cmd == "autostart":
            resp = client.call("set_autostart", value=ns.state)
        else:
            parser.print_help()
            return 1
    except DaemonError as ex:
        print(f"Error: {ex}", file=sys.stderr)
        return 1

    if not resp.get("ok", True):
        print(f"Error: {resp.get('error', 'Operation failed')}", file=sys.stderr)
        return 1
    _print_status(resp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
