"""Zero-dependency native Ubuntu Top Bar System Tray via Freedesktop D-Bus StatusNotifierItem + DBusMenu."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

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
    <signal name="NewTitle"/>
    <signal name="NewStatus"><arg type="s" name="status"/></signal>
    <signal name="XAyatanaNewLabel">
      <arg type="s" name="label"/>
      <arg type="s" name="guide"/>
    </signal>
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="IconThemePath" type="s" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <property name="XAyatanaLabel" type="s" access="read"/>
    <property name="XAyatanaLabelGuide" type="s" access="read"/>
  </interface>
</node>
"""

DBUSMENU_XML = """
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
    <property name="Version" type="u" access="read"/>
    <property name="Status" type="s" access="read"/>
  </interface>
</node>
"""

SNI_PATH = "/StatusNotifierItem"
MENU_PATH = "/MenuBar"


class UbuntuTrayIcon:
    """Publishes CleanPulse into GNOME Shell's `ubuntu-appindicators` top bar with live RAM label."""

    def __init__(
        self,
        icon_dir: Path,
        on_toggle_window: Callable[[], None],
        on_quick_clean: Callable[[], None],
        on_toggle_pin: Callable[[], None],
        on_toggle_sound: Callable[[], None],
        on_toggle_dark: Callable[[], None],
        on_toggle_autostart: Callable[[], None],
        on_quit: Callable[[], None],
        state_provider: Callable[[], dict],
    ) -> None:
        self._icon_dir = str(icon_dir)
        self._callbacks = {
            2: on_toggle_window,
            3: on_quick_clean,
            4: on_toggle_pin,
            5: on_toggle_sound,
            6: on_toggle_dark,
            7: on_toggle_autostart,
            9: on_quit,
        }
        self._on_activate = on_toggle_window
        self._state_provider = state_provider
        self._label = "RAM --%"
        self._status_summary = "Analizando..."
        self._revision = 1
        self._conn: Gio.DBusConnection | None = None
        self._reg_ids: list[int] = []
        self._name_owner_id = 0
        self._bus_name = f"org.kde.StatusNotifierItem-{os.getpid()}-1"

    def start(self) -> bool:
        try:
            self._conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        except Exception:
            return False

        sni_info = Gio.DBusNodeInfo.new_for_xml(SNI_XML).interfaces[0]
        menu_info = Gio.DBusNodeInfo.new_for_xml(DBUSMENU_XML).interfaces[0]

        self._reg_ids.append(
            self._conn.register_object(
                SNI_PATH, sni_info, self._on_sni_call, self._on_sni_get_prop, None
            )
        )
        self._reg_ids.append(
            self._conn.register_object(
                MENU_PATH, menu_info, self._on_menu_call, self._on_menu_get_prop, None
            )
        )
        self._name_owner_id = Gio.bus_own_name_on_connection(
            self._conn,
            self._bus_name,
            Gio.BusNameOwnerFlags.NONE,
            self._on_name_acquired,
            None,
        )
        return True

    def _on_name_acquired(self, conn: Gio.DBusConnection, _name: str) -> None:
        conn.call(
            "org.kde.StatusNotifierWatcher",
            "/StatusNotifierWatcher",
            "org.kde.StatusNotifierWatcher",
            "RegisterStatusNotifierItem",
            GLib.Variant("(s)", (self._bus_name,)),
            None,
            Gio.DBusCallFlags.NONE,
            3000,
            None,
            None,
        )

    def update_live_text(self, short_label: str, summary: str) -> None:
        self._label = short_label
        self._status_summary = summary
        if self._conn is None:
            return
        try:
            self._conn.emit_signal(
                None,
                SNI_PATH,
                "org.kde.StatusNotifierItem",
                "XAyatanaNewLabel",
                GLib.Variant("(ss)", (self._label, "RAM 100%")),
            )
            self.refresh_menu()
        except Exception:
            pass

    def refresh_menu(self) -> None:
        self._revision += 1
        if self._conn is None:
            return
        try:
            self._conn.emit_signal(
                None,
                MENU_PATH,
                "com.canonical.dbusmenu",
                "LayoutUpdated",
                GLib.Variant("(ui)", (self._revision, 0)),
            )
        except Exception:
            pass

    def stop(self) -> None:
        if self._conn is not None:
            for rid in self._reg_ids:
                try:
                    self._conn.unregister_object(rid)
                except Exception:
                    pass
            self._reg_ids.clear()
        if self._name_owner_id:
            Gio.bus_unown_name(self._name_owner_id)
            self._name_owner_id = 0

    def _on_sni_call(self, _conn, _sender, _path, _iface, method, _params, inv) -> None:
        if method in ("Activate", "SecondaryActivate"):
            GLib.idle_add(self._on_activate)
        inv.return_value(None)

    def _on_sni_get_prop(self, _conn, _sender, _path, _iface, prop) -> GLib.Variant:
        props = {
            "Category": GLib.Variant("s", "SystemServices"),
            "Id": GLib.Variant("s", "cleanpulse"),
            "Title": GLib.Variant("s", "CleanPulse"),
            "Status": GLib.Variant("s", "Active"),
            "IconName": GLib.Variant("s", "cleanpulse"),
            "IconThemePath": GLib.Variant("s", self._icon_dir),
            "ItemIsMenu": GLib.Variant("b", False),
            "Menu": GLib.Variant("o", MENU_PATH),
            "XAyatanaLabel": GLib.Variant("s", self._label),
            "XAyatanaLabelGuide": GLib.Variant("s", "RAM 100%"),
        }
        return props.get(prop, GLib.Variant("s", ""))

    def _menu_items(self) -> list[tuple[int, dict[str, GLib.Variant]]]:
        st = self._state_provider()
        vis = bool(st.get("visible", True))
        pin = bool(st.get("pinned", True))
        snd = bool(st.get("sound", True))
        drk = bool(st.get("dark", False))
        auto = bool(st.get("autostart", False))

        def toggle_props(label: str, active: bool) -> dict[str, GLib.Variant]:
            return {
                "label": GLib.Variant("s", label),
                "toggle-type": GLib.Variant("s", "checkmark"),
                "toggle-state": GLib.Variant("i", 1 if active else 0),
                "enabled": GLib.Variant("b", True),
                "visible": GLib.Variant("b", True),
            }

        return [
            (1, {"label": GLib.Variant("s", self._status_summary), "enabled": GLib.Variant("b", False), "visible": GLib.Variant("b", True)}),
            (2, {"label": GLib.Variant("s", "Ocultar gadget" if vis else "Mostrar gadget"), "enabled": GLib.Variant("b", True), "visible": GLib.Variant("b", True)}),
            (3, {"label": GLib.Variant("s", "Limpiar ahora (1 clic)"), "enabled": GLib.Variant("b", True), "visible": GLib.Variant("b", True)}),
            (10, {"type": GLib.Variant("s", "separator"), "visible": GLib.Variant("b", True)}),
            (4, toggle_props("Mantener siempre encima", pin)),
            (5, toggle_props("Sonido al limpiar", snd)),
            (6, toggle_props("Vidrio oscuro", drk)),
            (7, toggle_props("Iniciar con Ubuntu", auto)),
            (8, {"type": GLib.Variant("s", "separator"), "visible": GLib.Variant("b", True)}),
            (9, {"label": GLib.Variant("s", "Salir de CleanPulse"), "enabled": GLib.Variant("b", True), "visible": GLib.Variant("b", True)}),
        ]

    def _on_menu_get_prop(self, _conn, _sender, _path, _iface, prop) -> GLib.Variant:
        if prop == "Version":
            return GLib.Variant("u", 3)
        return GLib.Variant("s", "normal")

    def _on_menu_call(self, _conn, _sender, _path, _iface, method, params, inv) -> None:
        items = self._menu_items()
        if method == "GetLayout":
            children = [GLib.Variant("(ia{sv}av)", (item_id, props, [])) for item_id, props in items]
            root_props = {"children-display": GLib.Variant("s", "submenu")}
            inv.return_value(GLib.Variant("(u(ia{sv}av))", (self._revision, (0, root_props, children))))
        elif method == "GetGroupProperties":
            wanted = set(params.unpack()[0])
            out = [(i, p) for i, p in items if not wanted or i in wanted]
            inv.return_value(GLib.Variant("(a(ia{sv}))", (out,)))
        elif method == "GetProperty":
            item_id, name = params.unpack()
            val = GLib.Variant("s", "")
            for i, p in items:
                if i == item_id and name in p:
                    val = p[name]
                    break
            inv.return_value(GLib.Variant("(v)", (val,)))
        elif method == "AboutToShow":
            self.refresh_menu()
            inv.return_value(GLib.Variant("(b)", (True,)))
        elif method == "Event":
            item_id, ev_id, _data, _ts = params.unpack()
            if ev_id == "clicked" and item_id in self._callbacks:
                GLib.idle_add(self._callbacks[item_id])
            inv.return_value(None)
        else:
            inv.return_value(None)

