"""Pure Gio.DBus StatusNotifierItem + DBusMenu tray icon (works in GTK4 and GTK3)."""
from typing import Callable, Optional

from gi.repository import Gio, GLib

SNI_XML = """
<node>
  <interface name="org.kde.StatusNotifierItem">
    <method name="Activate">
      <arg type="i" name="x" direction="in"/>
      <arg type="i" name="y" direction="in"/>
    </method>
    <method name="SecondaryActivate">
      <arg type="i" name="x" direction="in"/>
      <arg type="i" name="y" direction="in"/>
    </method>
    <method name="ContextMenu">
      <arg type="i" name="x" direction="in"/>
      <arg type="i" name="y" direction="in"/>
    </method>
    <signal name="NewIcon"/>
    <signal name="NewToolTip"/>
    <signal name="NewStatus">
      <arg type="s" name="status"/>
    </signal>
    <property type="s" name="Category" access="read"/>
    <property type="s" name="Id" access="read"/>
    <property type="s" name="Title" access="read"/>
    <property type="s" name="Status" access="read"/>
    <property type="s" name="IconName" access="read"/>
    <property type="s" name="IconThemePath" access="read"/>
    <property type="o" name="Menu" access="read"/>
    <property type="b" name="ItemIsMenu" access="read"/>
    <property type="(sa(iiay)ss)" name="ToolTip" access="read"/>
  </interface>
</node>
"""

MENU_XML = """
<node>
  <interface name="com.canonical.dbusmenu">
    <method name="GetLayout">
      <arg type="i" name="parentId" direction="in"/>
      <arg type="i" name="recursionDepth" direction="in"/>
      <arg type="as" name="propertyNames" direction="in"/>
      <arg type="u" name="revision" direction="out"/>
      <arg type="(ia{sv}av)" name="layout" direction="out"/>
    </method>
    <method name="GetGroupProperties">
      <arg type="ai" name="ids" direction="in"/>
      <arg type="as" name="propertyNames" direction="in"/>
      <arg type="a(ia{sv})" name="properties" direction="out"/>
    </method>
    <method name="GetProperty">
      <arg type="i" name="id" direction="in"/>
      <arg type="s" name="name" direction="in"/>
      <arg type="v" name="value" direction="out"/>
    </method>
    <method name="Event">
      <arg type="i" name="id" direction="in"/>
      <arg type="s" name="eventId" direction="in"/>
      <arg type="v" name="data" direction="in"/>
      <arg type="u" name="timestamp" direction="in"/>
    </method>
    <method name="AboutToShow">
      <arg type="i" name="id" direction="in"/>
      <arg type="b" name="needUpdate" direction="out"/>
    </method>
    <signal name="LayoutUpdated">
      <arg type="u" name="revision"/>
      <arg type="i" name="parent"/>
    </signal>
    <property type="u" name="Version" access="read"/>
    <property type="s" name="TextDirection" access="read"/>
    <property type="s" name="Status" access="read"/>
    <property type="as" name="IconThemePath" access="read"/>
  </interface>
</node>
"""

SNI_PATH = "/StatusNotifierItem"
MENU_PATH = "/MenuBar"


class TrayIcon:
    """System tray icon over org.kde.StatusNotifierItem."""

    def __init__(
        self,
        icon_theme_path: str,
        on_show: Callable[[], None],
        on_toggle: Callable[[], None],
        on_exit: Callable[[], None],
    ):
        self.icon_theme_path = icon_theme_path or ""
        self.on_show = on_show
        self.on_toggle = on_toggle
        self.on_exit = on_exit

        self._running = False
        self._revision = 1
        self._bus: Optional[Gio.DBusConnection] = None
        self._reg_ids = []
        self.available = False
        self._start()

    def _start(self) -> None:
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        except Exception:
            return
        self._bus = bus

        sni_info = Gio.DBusNodeInfo.new_for_xml(SNI_XML)
        menu_info = Gio.DBusNodeInfo.new_for_xml(MENU_XML)

        reg1 = bus.register_object(
            SNI_PATH,
            sni_info.interfaces[0],
            self._sni_call,
            self._sni_get_prop,
            None,
        )
        reg2 = bus.register_object(
            MENU_PATH,
            menu_info.interfaces[0],
            self._menu_call,
            self._menu_get_prop,
            None,
        )
        self._reg_ids = [reg1, reg2]
        self.available = self._check_watcher_available(bus)
        if self.available:
            try:
                bus.call_sync(
                    "org.kde.StatusNotifierWatcher",
                    "/StatusNotifierWatcher",
                    "org.kde.StatusNotifierWatcher",
                    "RegisterStatusNotifierItem",
                    GLib.Variant("(s)", (SNI_PATH,)),
                    None,
                    Gio.DBusCallFlags.NONE,
                    1500,
                    None,
                )
            except Exception:
                self.available = False

    @staticmethod
    def _check_watcher_available(bus: Gio.DBusConnection) -> bool:
        try:
            res = bus.call_sync(
                "org.freedesktop.DBus",
                "/org/freedesktop/DBus",
                "org.freedesktop.DBus",
                "NameHasOwner",
                GLib.Variant("(s)", ("org.kde.StatusNotifierWatcher",)),
                GLib.VariantType("(b)"),
                Gio.DBusCallFlags.NONE,
                1000,
                None,
            )
            if not res.unpack()[0]:
                return False
            try:
                host = bus.call_sync(
                    "org.kde.StatusNotifierWatcher",
                    "/StatusNotifierWatcher",
                    "org.freedesktop.DBus.Properties",
                    "Get",
                    GLib.Variant("(ss)", ("org.kde.StatusNotifierWatcher", "IsStatusNotifierHostRegistered")),
                    GLib.VariantType("(v)"),
                    Gio.DBusCallFlags.NONE,
                    1000,
                    None,
                )
                return bool(host.unpack()[0])
            except Exception:
                return True
        except Exception:
            return False

    def set_running(self, on: bool) -> None:
        if self._running == on:
            return
        self._running = on
        self._revision += 1
        if not self._bus:
            return
        try:
            self._bus.emit_signal(None, SNI_PATH, "org.kde.StatusNotifierItem", "NewIcon", None)
            self._bus.emit_signal(None, SNI_PATH, "org.kde.StatusNotifierItem", "NewToolTip", None)
            self._bus.emit_signal(
                None,
                MENU_PATH,
                "com.canonical.dbusmenu",
                "LayoutUpdated",
                GLib.Variant("(ui)", (self._revision, 0)),
            )
        except Exception:
            pass

    def close(self) -> None:
        if self._bus:
            for rid in self._reg_ids:
                if rid:
                    try:
                        self._bus.unregister_object(rid)
                    except Exception:
                        pass
        self._reg_ids = []

    def _sni_call(self, _conn, _sender, _path, _iface, method, _params, invocation):
        if method in ("Activate", "SecondaryActivate"):
            GLib.idle_add(self.on_show)
        invocation.return_value(None)

    def _sni_get_prop(self, _conn, _sender, _path, _iface, prop):
        icon = "netunblock-on" if self._running else "netunblock-off"
        tip_sub = "ON" if self._running else "OFF"
        props = {
            "Category": GLib.Variant("s", "ApplicationStatus"),
            "Id": GLib.Variant("s", "netunblock"),
            "Title": GLib.Variant("s", "NetUnblock"),
            "Status": GLib.Variant("s", "Active"),
            "IconName": GLib.Variant("s", icon),
            "IconThemePath": GLib.Variant("s", self.icon_theme_path),
            "Menu": GLib.Variant("o", MENU_PATH),
            "ItemIsMenu": GLib.Variant("b", False),
            "ToolTip": GLib.Variant("(sa(iiay)ss)", (icon, [], "NetUnblock", f"NetUnblock - {tip_sub}")),
        }
        return props.get(prop)

    def _menu_items(self):
        toggle_label = "Stop" if self._running else "Start"
        return [
            (1, {"label": GLib.Variant("s", "Open NetUnblock"), "enabled": GLib.Variant("b", True), "visible": GLib.Variant("b", True)}),
            (2, {"label": GLib.Variant("s", toggle_label), "enabled": GLib.Variant("b", True), "visible": GLib.Variant("b", True)}),
            (3, {"type": GLib.Variant("s", "separator"), "visible": GLib.Variant("b", True)}),
            (4, {"label": GLib.Variant("s", "Exit"), "enabled": GLib.Variant("b", True), "visible": GLib.Variant("b", True)}),
        ]

    def _menu_call(self, _conn, _sender, _path, _iface, method, params, invocation):
        if method == "GetLayout":
            parent_id, _depth, _props = params.unpack()
            if parent_id == 0:
                children = [GLib.Variant("(ia{sv}av)", (item_id, item_props, [])) for item_id, item_props in self._menu_items()]
                root = (0, {"children-display": GLib.Variant("s", "submenu")}, children)
            else:
                match = next(((iid, ip) for iid, ip in self._menu_items() if iid == parent_id), None)
                root = (parent_id, match[1] if match else {}, [])
            invocation.return_value(GLib.Variant("(u(ia{sv}av))", (self._revision, root)))
            return

        if method == "GetGroupProperties":
            ids, _props = params.unpack()
            items = {iid: ip for iid, ip in self._menu_items()}
            res = [(iid, items[iid]) for iid in ids if iid in items]
            invocation.return_value(GLib.Variant("(a(ia{sv}))", (res,)))
            return

        if method == "GetProperty":
            item_id, name = params.unpack()
            items = {iid: ip for iid, ip in self._menu_items()}
            val = items.get(item_id, {}).get(name, GLib.Variant("s", ""))
            invocation.return_value(GLib.Variant("(v)", (val,)))
            return

        if method == "Event":
            item_id, event_id, _data, _ts = params.unpack()
            if event_id == "clicked":
                if item_id == 1:
                    GLib.idle_add(self.on_show)
                elif item_id == 2:
                    GLib.idle_add(self.on_toggle)
                elif item_id == 4:
                    GLib.idle_add(self.on_exit)
            invocation.return_value(None)
            return

        if method == "AboutToShow":
            invocation.return_value(GLib.Variant("(b)", (False,)))
            return

        invocation.return_value(None)

    def _menu_get_prop(self, _conn, _sender, _path, _iface, prop):
        if prop == "Version":
            return GLib.Variant("u", 3)
        if prop == "TextDirection":
            return GLib.Variant("s", "ltr")
        if prop == "Status":
            return GLib.Variant("s", "normal")
        if prop == "IconThemePath":
            return GLib.Variant("as", [self.icon_theme_path] if self.icon_theme_path else [])
        return None
