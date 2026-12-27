"""Expandable CCleaner + Process Inspector drawer (SRP: renders details & dispatches actions)."""

from __future__ import annotations

from typing import Callable

from gi.repository import Gtk, Pango

from fmt import fmt_bytes, fmt_mb


class CleanerDrawer(Gtk.Box):
    """Two-tab drawer (`Limpieza` / `Procesos`) kept collapsed until the user expands the widget."""

    def __init__(
        self,
        on_rescan: Callable[[], None],
        on_clean_selected: Callable[[list[str]], None],
        on_stop_pid: Callable[[int], None],
    ):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add_css_class("cp-drawer")
        self._on_rescan = on_rescan
        self._on_clean_selected = on_clean_selected
        self._on_stop_pid = on_stop_pid
        self._cat_checks: dict[str, Gtk.CheckButton] = {}
        self._cat_sizes: dict[str, Gtk.Label] = {}
        self._cat_subs: dict[str, Gtk.Label] = {}

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)

        switcher = Gtk.StackSwitcher()
        switcher.set_stack(self.stack)
        switcher.set_halign(Gtk.Align.FILL)
        self.append(switcher)

        # --- Tab 1: Categorized Cleaner (CCleaner-style) ---
        clean_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._cat_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        clean_page.append(self._cat_list)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_row.set_margin_top(2)
        self.rescan_btn = Gtk.Button(label="Analizar")
        self.rescan_btn.add_css_class("cp-secondary")
        self.rescan_btn.connect("clicked", lambda *_: self._on_rescan())
        btn_row.append(self.rescan_btn)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        btn_row.append(spacer)

        self.clean_sel_btn = Gtk.Button(label="Limpiar selección")
        self.clean_sel_btn.add_css_class("cp-primary")
        self.clean_sel_btn.connect("clicked", self._trigger_selected_clean)
        btn_row.append(self.clean_sel_btn)
        clean_page.append(btn_row)
        self.stack.add_titled(clean_page, "clean", "Limpieza")

        # --- Tab 2: Live Process & Pressure Inspector ---
        proc_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.pressure_lbl = Gtk.Label(label="Cargando telemetría del kernel...")
        self.pressure_lbl.add_css_class("cp-status-strip")
        self.pressure_lbl.set_xalign(0.0)
        proc_page.append(self.pressure_lbl)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sc.set_min_content_height(215)
        sc.set_max_content_height(240)
        self._proc_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        sc.set_child(self._proc_list)
        proc_page.append(sc)
        self.stack.add_titled(proc_page, "procs", "Procesos")

        self.append(self.stack)

    def selected_category_ids(self) -> list[str]:
        if not self._cat_checks:
            return ["browsers", "apps", "tmp", "trash"]
        return [cid for cid, cb in self._cat_checks.items() if cb.get_active()]

    def _trigger_selected_clean(self, *_) -> None:
        self._on_clean_selected(self.selected_category_ids())

    def set_busy(self, busy: bool) -> None:
        self.rescan_btn.set_sensitive(not busy)
        self.clean_sel_btn.set_sensitive(not busy)

    def update_scan(self, scan_data: dict) -> None:
        cats = scan_data.get("categories", [])
        if not self._cat_checks:
            for c in cats:
                cid = c["id"]
                card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                card.add_css_class("cp-row-card")

                cb = Gtk.CheckButton()
                cb.set_active(bool(c.get("default_enabled", True)))
                cb.set_valign(Gtk.Align.CENTER)
                card.append(cb)
                self._cat_checks[cid] = cb

                mid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
                mid.set_hexpand(True)
                title = Gtk.Label(label=c["label"])
                title.set_xalign(0.0)
                mid.append(title)

                sub = Gtk.Label(label="")
                sub.add_css_class("cp-muted")
                sub.set_xalign(0.0)
                sub.set_ellipsize(Pango.EllipsizeMode.END)
                mid.append(sub)
                self._cat_subs[cid] = sub
                card.append(mid)

                sz = Gtk.Label(label="0 B")
                sz.add_css_class("cp-size")
                sz.set_valign(Gtk.Align.CENTER)
                card.append(sz)
                self._cat_sizes[cid] = sz

                self._cat_list.append(card)

        for c in cats:
            cid = c["id"]
            if cid in self._cat_sizes:
                self._cat_sizes[cid].set_label(fmt_bytes(c.get("bytes", 0)))
                files_fmt = f"{int(c.get('files', 0)):,}".replace(",", ".")
                self._cat_subs[cid].set_label(f"{files_fmt} archivos · {c.get('description', '')}")

    def update_status_strip(self, st: dict) -> None:
        swap_u = fmt_mb(st.get("swap_used_mb", 0.0))
        swap_t = fmt_mb(st.get("swap_total_mb", 0.0))
        load1 = st.get("load_1m", 0.0)
        psi_m = st.get("psi_mem_avg10", 0.0)
        self.pressure_lbl.set_label(f"Swap {swap_u}/{swap_t}  |  Carga {load1:.2f}  |  Presión RAM {psi_m:.2f}%")

    def update_processes(self, proc_data: dict) -> None:
        while (child := self._proc_list.get_first_child()) is not None:
            self._proc_list.remove(child)

        procs = proc_data.get("processes", [])
        if not procs:
            empty = Gtk.Label(label="No se detectan procesos pesados ni inestables.")
            empty.add_css_class("cp-muted")
            empty.set_margin_top(16)
            self._proc_list.append(empty)
            return

        for p in procs[:12]:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row.add_css_class("cp-row-card")

            left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            left.set_hexpand(True)
            name_lbl = Gtk.Label(label=f"{p['name']}  (PID {p['pid']})")
            name_lbl.set_xalign(0.0)
            name_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            left.append(name_lbl)

            reason = p.get("unstable_reason", "")
            if reason:
                badge = Gtk.Label(label=reason)
                badge.add_css_class("cp-badge-warn")
                badge.set_halign(Gtk.Align.START)
                left.append(badge)
            row.append(left)

            ram_lbl = Gtk.Label(label=fmt_mb(p.get("rss_mb", 0.0)))
            ram_lbl.add_css_class("cp-size")
            ram_lbl.set_valign(Gtk.Align.CENTER)
            row.append(ram_lbl)

            if p.get("can_stop", False):
                pid = int(p["pid"])
                btn = Gtk.Button(label="Detener")
                btn.add_css_class("cp-danger")
                btn.set_valign(Gtk.Align.CENTER)
                btn.set_tooltip_text("Enviar señal de cierre seguro (SIGTERM)")
                btn.connect("clicked", lambda _b, target=pid: self._on_stop_pid(target))
                row.append(btn)

            self._proc_list.append(row)
