"""GTK4 / WebKitGTK 6 (with GTK3 / WebKit2 4.1 fallback) GUI hosting the shared animated UI."""
import datetime
import json
import os
import shutil
import subprocess
import sys
import threading
from typing import Any, Dict, Optional

import gi

_USING_GTK4 = False
try:
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    gi.require_version("WebKit", "6.0")
    from gi.repository import Gdk, Gio, GLib, Gtk, WebKit  # type: ignore

    _USING_GTK4 = True
except (ImportError, ValueError):
    try:
        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        gi.require_version("WebKit2", "4.1")
        from gi.repository import Gdk, Gio, GLib, Gtk, WebKit2 as WebKit  # type: ignore
    except (ImportError, ValueError) as exc:
        print(
            "NetUnblock GUI requires PyGObject + WebKitGTK (GTK4/WebKitGTK 6.0 or GTK3/WebKit2 4.1).\n"
            "On Fedora: sudo dnf install python3-gobject webkitgtk6.0\n"
            "On Ubuntu/Debian: sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-webkit-6.0\n"
            f"Details: {exc}",
            file=sys.stderr,
        )
        raise SystemExit(1)

from . import find_asset, find_assets_dir, find_ui_html
from .client import DaemonClient, DaemonError
from .config import get_user_ui_config_path, load_donate, load_kv, save_kv
from .tester import test_sites
from .tray import TrayIcon

GUIDE_TEXT = """READ THIS BEFORE USE

Which mode?
  - Mode 5 · Fixed TTL (recommended): use it for everything - games, game launchers, Discord, Steam and websites.
  - Something still won't connect? Stop, pick Mode 1 · Fragment, start again. Still not? Try Mode 2 · SNI split, 3 · Fake packets, then 4 · Basic.
  - "Test sites" quickly checks if the current mode works.

Games & Apps
  - Works system-wide for websites, launchers, Steam, Proton/Wine games and apps.
  - Riot CDN fix: enable if Riot patching/CDN routes are blocked on your network.
  - Ping or lag inside a match comes from your Wi-Fi or internet, not from NetUnblock.

Discord
  - Tick "Discord fix", then fully quit Discord (tray icon > Quit Discord) and open it again.

Good to know
  - The X button hides NetUnblock to the tray (or minimizes if your desktop has no tray) while the bypass keeps running.
  - Use the tray menu > Exit (or "netunblock stop") to turn everything off cleanly.
  - Tick "Start with Linux" so the background service starts automatically at boot."""


def _open_url(url: str) -> None:
    if not url:
        return
    if shutil.which("xdg-open"):
        subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        Gio.AppInfo.launch_default_for_uri(url, None)


def _sync_xdg_autostart(on: bool) -> None:
    autostart_dir = os.path.join(
        os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config"),
        "autostart",
    )
    entry = os.path.join(autostart_dir, "netunblock.desktop")
    if not on:
        if os.path.isfile(entry):
            try:
                os.unlink(entry)
            except OSError:
                pass
        return
    os.makedirs(autostart_dir, exist_ok=True)
    exe = shutil.which("netunblock") or "/usr/local/bin/netunblock"
    content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=NetUnblock\n"
        "Comment=Open NetUnblock in the system tray at login\n"
        f"Exec={exe} --tray\n"
        "Icon=netunblock\n"
        "Terminal=false\n"
        "Categories=Network;Utility;\n"
        "X-GNOME-Autostart-enabled=true\n"
    )
    with open(entry, "w", encoding="utf-8") as f:
        f.write(content)


class NetUnblockApp(Gtk.Application):
    """Single-instance GTK application hosting the animated WebKitGTK window."""

    def __init__(self, start_tray: bool = False):
        super().__init__(
            application_id="org.netunblock.App",
            flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE,
        )
        self.start_tray = start_tray
        self.window: Optional[Gtk.Window] = None
        self.webview: Optional[Any] = None
        self.tray: Optional[TrayIcon] = None
        self.client = DaemonClient()

        self.ui_cfg_path = get_user_ui_config_path()
        self.ui_cfg = load_kv(self.ui_cfg_path)
        self.state: Dict[str, Any] = {
            "platform": "linux",
            "on": False,
            "mode": 5,
            "auto": False,
            "discord": False,
            "riot": False,
            "theme": self.ui_cfg.get("theme") or "ember",
            "anim": self.ui_cfg.get("anim", "1") != "0",
        }
        self._last_log_id = 0
        self._tray_tip_shown = False
        self._exiting = False
        self._testing = False
        self._web_ready = False
        self._local_logs = []
        self._session_daemon = False
        self._op_lock = threading.Lock()

    def do_command_line(self, command_line):
        args = command_line.get_arguments()[1:]
        if "--tray" in args:
            self.start_tray = True
        self.activate()
        return 0

    def do_activate(self):
        if self.window is not None:
            self._show_window()
            return
        self._build_window()
        self._build_tray()
        self._start_poll_timer()
        if self.start_tray and self.tray and self.tray.available:
            self.start_tray = False
            self._set_web_active(False)
            self.window.set_visible(False)
        else:
            if self.start_tray:
                self.start_tray = False
                self._present_window()
                self._minimize_window()
            else:
                self._present_window()

    def _build_window(self) -> None:
        if _USING_GTK4:
            win = Gtk.ApplicationWindow(application=self)
            win.set_default_size(370, 580)
            win.set_decorated(False)
            win.set_resizable(False)
            win.set_title("NetUnblock")
            win.connect("close-request", self._on_close_request)
            win.connect("notify::is-active", lambda *_: self._sync_web_active())
        else:
            win = Gtk.ApplicationWindow(application=self)
            win.set_default_size(370, 580)
            win.set_decorated(False)
            win.set_resizable(False)
            win.set_title("NetUnblock")
            win.connect("delete-event", self._on_delete_event)
            win.connect("window-state-event", lambda *_: self._sync_web_active())

        self.window = win
        self._apply_dark_css(win)

        ucm = WebKit.UserContentManager()
        if _USING_GTK4:
            ucm.register_script_message_handler("netunblock", None)
        else:
            ucm.register_script_message_handler("netunblock")
        ucm.connect("script-message-received::netunblock", self._on_script_message)

        if _USING_GTK4:
            wv = WebKit.WebView(user_content_manager=ucm)
        else:
            wv = WebKit.WebView.new_with_user_content_manager(ucm)
        self.webview = wv

        rgba = Gdk.RGBA()
        rgba.parse("#050307")
        wv.set_background_color(rgba)
        wv.set_size_request(370, 580)

        settings = wv.get_settings()
        settings.set_enable_developer_extras(False)
        wv.connect("context-menu", lambda *_: True)

        if _USING_GTK4:
            overlay = Gtk.Overlay()
            overlay.set_child(wv)
            # Top-left 280x30 drag handle matches the titlebar while leaving right-side ◐ – ✕ buttons clickable.
            drag_handle = Gtk.WindowHandle()
            drag_handle.set_halign(Gtk.Align.START)
            drag_handle.set_valign(Gtk.Align.START)
            drag_box = Gtk.Box()
            drag_box.set_size_request(280, 30)
            drag_handle.set_child(drag_box)
            overlay.add_overlay(drag_handle)
            win.set_child(overlay)
        else:
            win.add(wv)
            wv.show_all()

        ui_path = find_ui_html()
        if os.path.isfile(ui_path):
            with open(ui_path, "r", encoding="utf-8") as f:
                html = f.read()
            wv.load_html(html, "https://netunblock.app/")
        else:
            wv.load_html("<html><body style='background:#050307;color:#fff;font-family:sans-serif;padding:24px'>UI file missing.</body></html>", "https://netunblock.app/")

    @staticmethod
    def _apply_dark_css(win: Gtk.Window) -> None:
        provider = Gtk.CssProvider()
        css = b"window { background-color: #050307; }"
        if _USING_GTK4:
            provider.load_from_data(css)
            Gtk.StyleContext.add_provider_for_display(
                win.get_display(),
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )
        else:
            provider.load_from_data(css)
            Gtk.StyleContext.add_provider_for_screen(
                win.get_screen(),
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

    def _build_tray(self) -> None:
        self.tray = TrayIcon(
            icon_theme_path=find_assets_dir(),
            on_show=self._show_window,
            on_toggle=lambda: self._run_daemon_op("toggle", lambda c: c.call("stop") if self.state["on"] else c.call("start")),
            on_exit=self._exit_app,
        )

    def _on_script_message(self, _ucm, payload) -> None:
        try:
            msg = payload.to_string() if _USING_GTK4 else payload.get_js_value().to_string()
        except Exception:
            return
        if not msg:
            return
        parts = msg.split(":")
        cmd = parts[0]

        if cmd == "ready":
            self._web_ready = True
            for line in self._local_logs:
                self._eval_js(f"nuLog({json.dumps(line)})")
            self._push_state()
            self._connect_initial()
        elif cmd == "toggle":
            self._run_daemon_op(
                "toggle",
                lambda c: c.call("stop") if self.state["on"] else c.call("start"),
            )
        elif cmd == "opt" and len(parts) == 3:
            key, val = parts[1], parts[2] == "1"
            if key == "auto":
                self._run_daemon_op("set_autostart", lambda c: c.call("set_autostart", value=val), after=lambda st: _sync_xdg_autostart(bool(st.get("autostart"))))
            elif key == "discord":
                self._run_daemon_op("set_discord", lambda c: c.call("set_discord", value=val))
            elif key == "riot":
                self._run_daemon_op("set_riot", lambda c: c.call("set_riot", value=val))
        elif cmd == "mode" and len(parts) == 2:
            try:
                num = int(parts[1])
            except ValueError:
                return
            self._run_daemon_op("set_mode", lambda c: c.call("set_mode", mode=num))
        elif cmd == "theme" and len(parts) == 2:
            self.state["theme"] = parts[1]
            self.ui_cfg["theme"] = parts[1]
            save_kv(self.ui_cfg_path, self.ui_cfg)
        elif cmd == "anim" and len(parts) == 2:
            anim = parts[1] != "0"
            self.state["anim"] = anim
            self.ui_cfg["anim"] = "1" if anim else "0"
            save_kv(self.ui_cfg_path, self.ui_cfg)
            self._push_state()
        elif cmd == "test":
            self._run_tests()
        elif cmd == "guide":
            self._show_guide_dialog()
        elif cmd == "support":
            self._show_support_dialog()
        elif cmd == "drag" and not _USING_GTK4 and self.window:
            try:
                self.window.begin_move_drag(1, 0, 0, Gdk.CURRENT_TIME)
            except Exception:
                pass
        elif cmd == "min":
            self._minimize_window()
        elif cmd == "close":
            self._hide_or_minimize()

    def _connect_initial(self) -> None:
        def worker():
            st = self.client.ping()
            if st is None and self.client._systemd_unit_exists():
                try:
                    st = self.client.ensure_daemon()
                except DaemonError as ex:
                    GLib.idle_add(self._append_log, str(ex))
                    return
            if st is not None:
                GLib.idle_add(self._apply_daemon_status, st)
                self._fetch_logs()
            else:
                GLib.idle_add(self._append_log, "Ready. Click the switch to start.")

        threading.Thread(target=worker, daemon=True).start()

    def _run_daemon_op(self, _name: str, fn, after=None) -> None:
        def worker():
            with self._op_lock:
                try:
                    self.client.ensure_daemon()
                    resp = fn(self.client)
                except DaemonError as ex:
                    GLib.idle_add(self._append_log, str(ex))
                    GLib.idle_add(self._push_state)
                    return
                if after and resp.get("ok", True):
                    try:
                        after(resp)
                    except Exception:
                        pass
                GLib.idle_add(self._apply_daemon_status, resp)
                self._fetch_logs()

        threading.Thread(target=worker, daemon=True).start()

    def _fetch_logs(self) -> None:
        try:
            resp = self.client.call("logs", since=self._last_log_id)
        except Exception:
            return
        lines = resp.get("lines") or []
        last = int(resp.get("last", self._last_log_id))
        if last > self._last_log_id:
            self._last_log_id = last
        for line in lines:
            GLib.idle_add(self._emit_log_line, line)

    def _start_poll_timer(self) -> None:
        def on_tick():
            if self._exiting:
                return False
            def worker():
                st = self.client.ping()
                if st is not None:
                    GLib.idle_add(self._apply_daemon_status, st)
                    self._fetch_logs()
            threading.Thread(target=worker, daemon=True).start()
            return True

        GLib.timeout_add_seconds(2, on_tick)

    def _apply_daemon_status(self, st: Dict[str, Any]) -> None:
        if "running" in st:
            self.state["on"] = bool(st["running"])
        if "mode" in st:
            self.state["mode"] = int(st["mode"])
        if "autostart" in st:
            self.state["auto"] = bool(st["autostart"])
        if "discord" in st:
            self.state["discord"] = bool(st["discord"])
        if "riot" in st:
            self.state["riot"] = bool(st["riot"])
        if "session" in st:
            self._session_daemon = bool(st["session"])
        if self.tray:
            self.tray.set_running(self.state["on"])
        self._push_state()

    def _append_log(self, msg: str) -> None:
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self._emit_log_line(f"{ts}  {msg}")

    def _emit_log_line(self, line: str) -> None:
        self._local_logs.append(line)
        if len(self._local_logs) > 300:
            self._local_logs.pop(0)
        if self._web_ready:
            self._eval_js(f"nuLog({json.dumps(line)})")

    def _push_state(self) -> None:
        if self._web_ready:
            self._eval_js(f"nuState({json.dumps(self.state)})")

    def _eval_js(self, script: str) -> None:
        if not self.webview:
            return
        if _USING_GTK4:
            self.webview.evaluate_javascript(script, -1, None, None, None, None, None)
        else:
            self.webview.run_javascript(script, None, None, None)

    def _set_web_active(self, active: bool) -> None:
        if self._web_ready:
            self._eval_js(f"nuSetActive({'true' if active else 'false'})")

    def _sync_web_active(self) -> None:
        if not self.window:
            return
        visible = self.window.get_visible()
        self._set_web_active(visible)

    def _present_window(self) -> None:
        if not self.window:
            return
        self.window.set_visible(True)
        self.window.present()
        self._set_web_active(True)
        self._push_state()

    def _show_window(self) -> None:
        self._present_window()

    def _minimize_window(self) -> None:
        if not self.window:
            return
        self._set_web_active(False)
        if _USING_GTK4:
            self.window.minimize()
        else:
            self.window.iconify()

    def _hide_or_minimize(self) -> None:
        if self.tray and self.tray.available and self.window:
            self._set_web_active(False)
            self.window.set_visible(False)
            if not self._tray_tip_shown:
                self._tray_tip_shown = True
                notif = Gio.Notification.new("NetUnblock is still running")
                notif.set_body("It keeps working in the background. Use the tray icon to reopen or Exit.")
                self.send_notification("tray-bg", notif)
        else:
            self._minimize_window()

    def _on_close_request(self, _win) -> bool:
        if self._exiting:
            return False
        self._hide_or_minimize()
        return True

    def _on_delete_event(self, _win, _evt) -> bool:
        if self._exiting:
            return False
        self._hide_or_minimize()
        return True

    def _exit_app(self) -> None:
        self._exiting = True
        def cleanup():
            st = self.client.ping()
            if st is not None:
                try:
                    if st.get("session"):
                        self.client.call("shutdown", cleanup_dns=True)
                    elif not st.get("autostart"):
                        self.client.call("stop")
                except Exception:
                    pass
            GLib.idle_add(self._finish_quit)

        threading.Thread(target=cleanup, daemon=True).start()

    def _finish_quit(self) -> None:
        if self.tray:
            self.tray.close()
        self.quit()

    def _run_tests(self) -> None:
        if self._testing:
            return
        self._testing = True
        self._append_log("Testing...")

        def worker():
            try:
                test_sites(callback=lambda line: GLib.idle_add(self._append_log, line))
            finally:
                self._testing = False

        threading.Thread(target=worker, daemon=True).start()

    def _show_guide_dialog(self) -> None:
        dlg = Gtk.Window(title="Read before use", transient_for=self.window, modal=True)
        dlg.set_default_size(500, 420)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self._set_margins(box, 16)

        sw = Gtk.ScrolledWindow()
        sw.set_vexpand(True)
        tv = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD)
        tv.get_buffer().set_text(GUIDE_TEXT)
        self._set_margins(tv, 8)
        if _USING_GTK4:
            sw.set_child(tv)
            box.append(sw)
        else:
            sw.add(tv)
            box.pack_start(sw, True, True, 0)

        ok = Gtk.Button(label="OK")
        ok.set_halign(Gtk.Align.END)
        ok.connect("clicked", lambda *_: dlg.close() if _USING_GTK4 else dlg.destroy())
        if _USING_GTK4:
            box.append(ok)
            dlg.set_child(box)
            dlg.present()
        else:
            box.pack_end(ok, False, False, 0)
            dlg.add(box)
            dlg.show_all()

    def _show_support_dialog(self) -> None:
        donate = load_donate()
        upi = donate.get("upi_id", "illusiont@ptyes")
        intl = donate.get("international", "https://ko-fi.com/nonrender77")
        gh = donate.get("github", "https://github.com/violet-non-rendered-object/NetUnblock")

        dlg = Gtk.Window(title="Support NetUnblock", transient_for=self.window, modal=True)
        dlg.set_default_size(360, 480)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._set_margins(box, 18)

        lbl1 = Gtk.Label(label="Thanks for supporting!")
        lbl1.set_halign(Gtk.Align.START)
        lbl2 = Gtk.Label(label="India: pay with UPI (GPay, PhonePe, Paytm)")
        lbl2.set_halign(Gtk.Align.START)
        self._add_child(box, lbl1)
        self._add_child(box, lbl2)

        qr_path = find_asset("upi_qr.png")
        if qr_path:
            if _USING_GTK4:
                img = Gtk.Picture.new_for_filename(qr_path)
                img.set_can_shrink(True)
                img.set_size_request(210, 210)
            else:
                img = Gtk.Image.new_from_file(qr_path)
                img.set_size_request(210, 210)
            self._add_child(box, img)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        entry = Gtk.Entry()
        entry.set_text(upi)
        entry.set_editable(False)
        entry.set_hexpand(True)
        copy_btn = Gtk.Button(label="Copy")

        def do_copy(_btn):
            if _USING_GTK4:
                dlg.get_clipboard().set(upi)
            else:
                Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(upi, -1)
            copy_btn.set_label("Copied!")

        copy_btn.connect("clicked", do_copy)
        self._add_child(row, entry)
        self._add_child(row, copy_btn)
        self._add_child(box, row)

        kofi_btn = Gtk.Button(label="Support on Ko-fi (card / PayPal)")
        kofi_btn.connect("clicked", lambda *_: _open_url(intl))
        gh_btn = Gtk.Button(label="GitHub")
        gh_btn.connect("clicked", lambda *_: _open_url(gh))
        close_btn = Gtk.Button(label="Close")
        close_btn.set_halign(Gtk.Align.END)
        close_btn.connect("clicked", lambda *_: dlg.close() if _USING_GTK4 else dlg.destroy())

        self._add_child(box, kofi_btn)
        self._add_child(box, gh_btn)
        self._add_child(box, close_btn)

        if _USING_GTK4:
            dlg.set_child(box)
            dlg.present()
        else:
            dlg.add(box)
            dlg.show_all()

    @staticmethod
    def _set_margins(widget, px: int) -> None:
        widget.set_margin_top(px)
        widget.set_margin_bottom(px)
        widget.set_margin_start(px)
        widget.set_margin_end(px)

    @staticmethod
    def _add_child(box, child) -> None:
        if _USING_GTK4:
            box.append(child)
        else:
            box.pack_start(child, False, False, 0)


def main(start_tray: bool = False) -> int:
    app = NetUnblockApp(start_tray=start_tray)
    return app.run(sys.argv)
