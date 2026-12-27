#!/usr/bin/env python3
"""CleanPulse Floating Translucent Desktop Gadget + Background Ubuntu Tray Daemon."""

from __future__ import annotations

import json
import sys
from pathlib import Path

UI_DIR = Path(__file__).resolve().parent
ROOT_DIR = UI_DIR.parent
ASSETS_DIR = ROOT_DIR / "assets"
CONFIG_FILE = Path.home() / ".config" / "cleanpulse" / "prefs.json"
AUTOSTART_FILE = Path.home() / ".config" / "autostart" / "cleanpulse.desktop"

if str(UI_DIR) not in sys.path:
    sys.path.insert(0, str(UI_DIR))

from theme import APP_CSS, isolate_gtk_theme  # noqa: E402

isolate_gtk_theme()

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

try:
    gi.require_version("Notify", "0.7")
    from gi.repository import Notify

    Notify.init("CleanPulse")
except Exception:
    Notify = None

from bridge import CoreBridge  # noqa: E402
from drawer import CleanerDrawer  # noqa: E402
from floating import FloatingBridge  # noqa: E402
from fmt import fmt_bytes, health_headline  # noqa: E402
from gauge import RingGauge  # noqa: E402
from tray import UbuntuTrayIcon  # noqa: E402


def _load_prefs() -> dict:
    defaults = {"dark": True, "sound": True, "pinned": True}
    try:
        if CONFIG_FILE.exists():
            defaults.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
    except Exception:
        pass
    return defaults


def _save_prefs(prefs: dict) -> None:
    try:
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(prefs, indent=2), encoding="utf-8")
    except Exception:
        pass


def _notify(title: str, body: str) -> None:
    if Notify is None:
        return
    try:
        n = Notify.Notification.new(title, body, str(ASSETS_DIR / "cleanpulse.svg"))
        n.set_timeout(3200)
        n.show()
    except Exception:
        pass


class CleanPulseWindow(Gtk.ApplicationWindow):
    def __init__(
        self,
        app: "CleanPulseApp",
        bridge: CoreBridge,
        floating: FloatingBridge,
        prefs: dict,
    ):
        super().__init__(application=app, title="CleanPulse")
        self.cp_app = app
        self.bridge = bridge
        self.floating = floating
        self.prefs = prefs
        self.dark = bool(prefs.get("dark", True))
        self.sound_enabled = bool(prefs.get("sound", True))
        self.pinned = bool(prefs.get("pinned", True))
        self.busy = False
        self.last_status: dict = {}
        self.last_junk_bytes = 0
        self._flash_msg = ""
        self._positioned = False
        self._hid_notice_shown = False

        self.add_css_class("cp-window")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_default_size(406, -1)

        # Hide to background tray instead of closing the app!
        self.connect("close-request", self._on_close_request)
        self.connect("map", self._on_mapped)

        self._install_css()
        self._build_ui()
        self._apply_theme()
        self._refresh_all()
        GLib.timeout_add_seconds(3, self._poll_status)

    def _on_close_request(self, *_) -> bool:
        self.hide_to_tray()
        return True  # Prevent destroy; stays alive in Ubuntu top bar tray

    def _on_mapped(self, *_) -> None:
        GLib.timeout_add(60, self._apply_floating_hints)

    def _apply_floating_hints(self) -> bool:
        self.floating.apply_gadget_mode(self, always_on_top=self.pinned, skip_taskbar=True)
        if not self._positioned:
            self._positioned = self.floating.position_top_right(self)
        return False

    def hide_to_tray(self) -> None:
        self.set_visible(False)
        if self.cp_app.tray:
            self.cp_app.tray.refresh_menu()
        if not self._hid_notice_shown:
            self._hid_notice_shown = True
            _notify("CleanPulse sigue activo", "Quedó en la barra superior. Haz clic en el ícono para volver a verlo o limpiar.")

    def toggle_visibility(self) -> None:
        if self.get_visible():
            self.hide_to_tray()
        else:
            self.present()
            GLib.timeout_add(50, self._apply_floating_hints)
            if self.cp_app.tray:
                self.cp_app.tray.refresh_menu()

    def _install_css(self) -> None:
        provider = Gtk.CssProvider()
        provider.load_from_data(APP_CSS.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_USER + 50,
        )

    def _apply_theme(self) -> None:
        gset = Gtk.Settings.get_default()
        if gset is not None:
            gset.set_property("gtk-theme-name", "Adwaita")
            gset.set_property("gtk-application-prefer-dark-theme", self.dark)
        if self.dark:
            self.add_css_class("dark")
        else:
            self.remove_css_class("dark")
        self.gauge.set_dark(self.dark)
        self.theme_btn.set_icon_name("weather-clear-symbolic" if self.dark else "weather-clear-night-symbolic")
        self.pin_btn.add_css_class("active") if self.pinned else self.pin_btn.remove_css_class("active")
        self.sound_btn.set_icon_name(
            "audio-volume-high-symbolic" if self.sound_enabled else "audio-volume-muted-symbolic"
        )

    def _build_ui(self) -> None:
        shell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        shell.add_css_class("cp-shell")

        # Frameless draggable glass handle (drag gadget from anywhere on top strip or compact card!)
        handle = Gtk.WindowHandle()
        top_group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        drag_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        drag_bar.add_css_class("cp-drag-bar")

        self.status_dot = Gtk.Box()
        self.status_dot.add_css_class("cp-dot")
        self.status_dot.set_valign(Gtk.Align.CENTER)
        drag_bar.append(self.status_dot)

        brand = Gtk.Label(label="CLEANPULSE")
        brand.add_css_class("cp-brand")
        brand.set_hexpand(True)
        brand.set_xalign(0.0)
        drag_bar.append(brand)

        self.pin_btn = Gtk.Button.new_from_icon_name("view-pin-symbolic")
        self.pin_btn.add_css_class("cp-icon-btn")
        self.pin_btn.set_tooltip_text("Mantener siempre encima")
        self.pin_btn.connect("clicked", lambda *_: self.toggle_pin())
        drag_bar.append(self.pin_btn)

        self.theme_btn = Gtk.Button.new_from_icon_name("weather-clear-symbolic")
        self.theme_btn.add_css_class("cp-icon-btn")
        self.theme_btn.set_tooltip_text("Alternar vidrio claro / oscuro")
        self.theme_btn.connect("clicked", lambda *_: self.toggle_theme())
        drag_bar.append(self.theme_btn)

        self.sound_btn = Gtk.Button.new_from_icon_name("audio-volume-high-symbolic")
        self.sound_btn.add_css_class("cp-icon-btn")
        self.sound_btn.set_tooltip_text("Sonido al completar limpieza")
        self.sound_btn.connect("clicked", lambda *_: self.toggle_sound())
        drag_bar.append(self.sound_btn)

        hide_btn = Gtk.Button.new_from_icon_name("window-minimize-symbolic")
        hide_btn.add_css_class("cp-icon-btn")
        hide_btn.set_tooltip_text("Ocultar a la barra superior (queda en segundo plano)")
        hide_btn.connect("clicked", lambda *_: self.hide_to_tray())
        drag_bar.append(hide_btn)

        top_group.append(drag_bar)

        # --- Compact Floating Monitor Pill (Advanced SystemCare-style) ---
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        card.add_css_class("cp-widget-card")

        self.gauge = RingGauge(size=68)
        self.gauge.set_valign(Gtk.Align.CENTER)
        card.append(self.gauge)

        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        info_box.set_hexpand(True)
        info_box.set_valign(Gtk.Align.CENTER)

        self.headline_lbl = Gtk.Label(label="Analizando sistema...")
        self.headline_lbl.add_css_class("cp-headline")
        self.headline_lbl.set_xalign(0.0)
        info_box.append(self.headline_lbl)

        self.metrics_lbl = Gtk.Label(label="CPU --%  ·  Disco --%  ·  Basura --")
        self.metrics_lbl.add_css_class("cp-muted")
        self.metrics_lbl.set_xalign(0.0)
        info_box.append(self.metrics_lbl)
        card.append(info_box)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        actions.set_valign(Gtk.Align.CENTER)

        self.quick_clean_btn = Gtk.Button(label="Limpiar")
        self.quick_clean_btn.add_css_class("cp-primary")
        self.quick_clean_btn.set_tooltip_text("Limpieza rápida en 1 clic")
        self.quick_clean_btn.connect("clicked", lambda *_: self.run_clean(self.drawer.selected_category_ids()))
        actions.append(self.quick_clean_btn)

        self.expand_btn = Gtk.Button.new_from_icon_name("pan-down-symbolic")
        self.expand_btn.add_css_class("cp-icon-btn")
        self.expand_btn.set_tooltip_text("Mostrar detalles y procesos")
        self.expand_btn.connect("clicked", self._toggle_drawer)
        actions.append(self.expand_btn)
        card.append(actions)

        top_group.append(card)
        handle.set_child(top_group)
        shell.append(handle)

        # --- Expandable Glass Drawer ---
        self.revealer = Gtk.Revealer()
        self.revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.revealer.set_transition_duration(180)
        self.revealer.set_reveal_child(False)

        self.drawer = CleanerDrawer(
            on_rescan=self.refresh_scan,
            on_clean_selected=self.run_clean,
            on_stop_pid=self.stop_process,
        )
        self.revealer.set_child(self.drawer)
        shell.append(self.revealer)

        self.set_child(shell)

    def _persist_prefs(self) -> None:
        self.prefs.update({"dark": self.dark, "sound": self.sound_enabled, "pinned": self.pinned})
        _save_prefs(self.prefs)
        if self.cp_app.tray:
            self.cp_app.tray.refresh_menu()

    def toggle_pin(self) -> None:
        self.pinned = not self.pinned
        self.floating.set_always_on_top(self, self.pinned)
        self._apply_theme()
        self._persist_prefs()

    def toggle_theme(self) -> None:
        self.dark = not self.dark
        self._apply_theme()
        self._persist_prefs()

    def toggle_sound(self) -> None:
        self.sound_enabled = not self.sound_enabled
        self._apply_theme()
        self._persist_prefs()

    def _toggle_drawer(self, *_) -> None:
        opened = not self.revealer.get_reveal_child()
        self.revealer.set_reveal_child(opened)
        self.expand_btn.set_icon_name("pan-up-symbolic" if opened else "pan-down-symbolic")
        if opened:
            self.expand_btn.add_css_class("active")
            self.refresh_processes()
        else:
            self.expand_btn.remove_css_class("active")
            self.set_default_size(406, -1)

    def _refresh_all(self) -> None:
        self._poll_status()
        self.refresh_scan()
        self.refresh_processes()

    def _poll_status(self) -> bool:
        self.bridge.run_async(self.bridge.status, self._on_status, GLib.idle_add)
        if self.get_visible() and self.revealer.get_reveal_child():
            self.refresh_processes()
        return True

    def _on_status(self, st: dict) -> bool:
        if "ram_pct" not in st:
            return False
        self.last_status = st
        lvl = st.get("health_level", "ok")
        self.gauge.set_state(st["ram_pct"], lvl, self.dark)
        self.status_dot.remove_css_class("warn")
        self.status_dot.remove_css_class("high")
        if lvl in ("warn", "high"):
            self.status_dot.add_css_class(lvl)
        self.drawer.update_status_strip(st)
        self._sync_labels()
        self._sync_tray_text()
        return False

    def refresh_scan(self) -> None:
        self.bridge.run_async(self.bridge.scan, self._on_scan, GLib.idle_add)

    def _on_scan(self, data: dict) -> bool:
        if "total_bytes" not in data:
            return False
        self.last_junk_bytes = int(data["total_bytes"])
        self.drawer.update_scan(data)
        self._sync_labels()
        self._sync_tray_text()
        return False

    def refresh_processes(self) -> None:
        self.bridge.run_async(self.bridge.processes, self._on_processes, GLib.idle_add)

    def _on_processes(self, data: dict) -> bool:
        if "processes" in data:
            self.drawer.update_processes(data)
        return False

    def _sync_labels(self) -> None:
        if self.busy:
            self.headline_lbl.set_label("Limpiando temporales...")
        elif self._flash_msg:
            self.headline_lbl.set_label(self._flash_msg)
        else:
            self.headline_lbl.set_label(health_headline(self.last_status, self.last_junk_bytes))

        cpu = self.last_status.get("cpu_pct", 0.0)
        disk = self.last_status.get("disk_pct", 0.0)
        self.metrics_lbl.set_label(f"CPU {cpu:.0f}%  ·  Disco {disk:.0f}%  ·  Basura {fmt_bytes(self.last_junk_bytes)}")

    def _sync_tray_text(self) -> None:
        if not self.cp_app.tray or "ram_pct" not in self.last_status:
            return
        ram = int(round(self.last_status["ram_pct"]))
        disk = int(round(self.last_status.get("disk_pct", 0.0)))
        self.cp_app.tray.update_live_text(
            f"RAM {ram}%",
            f"RAM {ram}%  ·  Disco {disk}%  ·  Basura {fmt_bytes(self.last_junk_bytes)}",
        )

    def run_clean(self, categories: list[str], from_tray: bool = False) -> None:
        if self.busy:
            return
        self.busy = True
        self._flash_msg = ""
        self.quick_clean_btn.set_sensitive(False)
        self.drawer.set_busy(True)
        self.gauge.set_cleaning(True)
        self._sync_labels()
        self.bridge.run_async(
            lambda: self.bridge.clean(categories),
            lambda rep: self._on_clean_done(rep, from_tray),
            GLib.idle_add,
        )

    def _on_clean_done(self, rep: dict, from_tray: bool) -> bool:
        self.busy = False
        self.quick_clean_btn.set_sensitive(True)
        self.drawer.set_busy(False)
        self.gauge.set_cleaning(False)

        freed = int(rep.get("freed_bytes", 0))
        files = int(rep.get("removed_files", 0))
        msg = f"{fmt_bytes(freed)} liberados ({files} arch.)" if freed > 0 else "Sistema ya limpio"
        self._flash_msg = msg
        self._sync_labels()

        if self.sound_enabled:
            self.bridge.run_async(self.bridge.play_chime, lambda _r: False, GLib.idle_add)

        if from_tray or not self.get_visible():
            _notify("CleanPulse — Limpieza completada", msg)

        self._refresh_all()
        GLib.timeout_add_seconds(5, self._clear_flash)
        return False

    def _clear_flash(self) -> bool:
        self._flash_msg = ""
        self._sync_labels()
        return False

    def stop_process(self, pid: int) -> None:
        def _done(res: dict) -> bool:
            self._flash_msg = res.get("message", "")[:34]
            self._sync_labels()
            self.refresh_processes()
            self._poll_status()
            GLib.timeout_add_seconds(4, self._clear_flash)
            return False

        self.bridge.run_async(lambda: self.bridge.stop_process(pid), _done, GLib.idle_add)


class CleanPulseApp(Gtk.Application):
    def __init__(self, start_dark: bool | None = None, start_minimized: bool = False, standalone: bool = False):
        flags = Gio.ApplicationFlags.NON_UNIQUE if standalone else Gio.ApplicationFlags.FLAGS_NONE
        super().__init__(application_id="org.cleanpulse.desktop", flags=flags)
        self.start_dark = start_dark
        self.start_minimized = start_minimized
        self.standalone = standalone
        self.bridge = CoreBridge()
        self.floating = FloatingBridge()
        self.win: CleanPulseWindow | None = None
        self.tray: UbuntuTrayIcon | None = None
        self._held = False

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        if not self.standalone:
            # Keep background tray daemon alive even when the floating gadget is hidden
            self.hold()
            self._held = True

    def do_activate(self) -> None:
        if self.win is None:
            prefs = _load_prefs()
            if self.start_dark is not None:
                prefs["dark"] = self.start_dark
            self.win = CleanPulseWindow(self, self.bridge, self.floating, prefs)
            if not self.standalone:
                self._start_tray()
            if not self.start_minimized:
                self.win.present()
        else:
            # Re-clicking desktop icon brings the floating gadget right back to front
            self.win.present()
            GLib.timeout_add(50, self.win._apply_floating_hints)
            if self.tray:
                self.tray.refresh_menu()

    def _start_tray(self) -> None:
        self.tray = UbuntuTrayIcon(
            icon_dir=ASSETS_DIR,
            on_toggle_window=lambda: self.win and self.win.toggle_visibility(),
            on_quick_clean=lambda: self.win and self.win.run_clean(self.win.drawer.selected_category_ids(), from_tray=True),
            on_toggle_pin=lambda: self.win and self.win.toggle_pin(),
            on_toggle_sound=lambda: self.win and self.win.toggle_sound(),
            on_toggle_dark=lambda: self.win and self.win.toggle_theme(),
            on_toggle_autostart=self.toggle_autostart,
            on_quit=self.quit_completely,
            state_provider=self._tray_state,
        )
        self.tray.start()

    def _tray_state(self) -> dict:
        if self.win is None:
            return {}
        return {
            "visible": self.win.get_visible(),
            "pinned": self.win.pinned,
            "sound": self.win.sound_enabled,
            "dark": self.win.dark,
            "autostart": AUTOSTART_FILE.exists(),
        }

    def toggle_autostart(self) -> None:
        if AUTOSTART_FILE.exists():
            AUTOSTART_FILE.unlink(missing_ok=True)
        else:
            AUTOSTART_FILE.parent.mkdir(parents=True, exist_ok=True)
            AUTOSTART_FILE.write_text(
                "[Desktop Entry]\n"
                "Version=1.0\n"
                "Type=Application\n"
                "Name=CleanPulse\n"
                "Comment=Widget flotante de limpieza y monitoreo Linux\n"
                f"Exec={ROOT_DIR / 'cleanpulse'} --minimized\n"
                f"Icon={ASSETS_DIR / 'cleanpulse.svg'}\n"
                "Terminal=false\n"
                "X-GNOME-Autostart-enabled=true\n",
                encoding="utf-8",
            )
        if self.tray:
            self.tray.refresh_menu()

    def quit_completely(self) -> None:
        if self.tray:
            self.tray.stop()
        if self._held:
            self.release()
            self._held = False
        self.quit()


def main() -> int:
    start_dark: bool | None = None
    if "--dark" in sys.argv:
        start_dark = True
    elif "--light" in sys.argv:
        start_dark = False
    minimized = "--minimized" in sys.argv
    app = CleanPulseApp(start_dark=start_dark, start_minimized=minimized)
    return app.run(["cleanpulse"])


if __name__ == "__main__":
    raise SystemExit(main())
