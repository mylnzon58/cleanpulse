"""Precision Cairo circular ring gauge (Advanced SystemCare-style monitor ring)."""

from __future__ import annotations

import math

import cairo
from gi.repository import GLib, Gtk

from fmt import health_rgb


class RingGauge(Gtk.DrawingArea):
    """Smooth animated circular gauge displaying live RAM% and cleaning sweep feedback."""

    def __init__(self, size: int = 68):
        super().__init__()
        self.set_content_width(size)
        self.set_content_height(size)
        self.set_draw_func(self._on_draw)

        self._value = 0.0
        self._target = 0.0
        self._level = "ok"
        self._dark = False
        self._cleaning = False
        self._sweep_angle = 0.0
        self._check_ticks = 0
        self._anim_id = 0

    def set_state(self, pct: float, level: str, dark: bool) -> None:
        self._target = max(0.0, min(100.0, float(pct)))
        self._level = level
        self._dark = dark
        self._ensure_anim()
        self.queue_draw()

    def set_dark(self, dark: bool) -> None:
        self._dark = dark
        self.queue_draw()

    def set_cleaning(self, active: bool) -> None:
        self._cleaning = active
        if not active:
            self._check_ticks = 28  # ~0.9s crisp completion indicator
        self._ensure_anim()
        self.queue_draw()

    def _ensure_anim(self) -> None:
        if self._anim_id == 0:
            self._anim_id = GLib.timeout_add(33, self._tick)

    def _tick(self) -> bool:
        dirty = False
        diff = self._target - self._value
        if abs(diff) > 0.25:
            self._value += diff * 0.24
            dirty = True
        elif self._value != self._target:
            self._value = self._target
            dirty = True

        if self._cleaning:
            self._sweep_angle = (self._sweep_angle + 0.26) % (2.0 * math.pi)
            dirty = True
        elif self._check_ticks > 0:
            self._check_ticks -= 1
            dirty = True

        if dirty:
            self.queue_draw()
            return True

        self._anim_id = 0
        return False

    def _on_draw(self, _area, ctx: cairo.Context, width: int, height: int) -> None:
        cx = width / 2.0
        cy = height / 2.0
        radius = min(width, height) / 2.0 - 5.5
        stroke_w = 5.5

        # Subtle frosted ring track
        if self._dark:
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.14)
        else:
            ctx.set_source_rgba(0.06, 0.09, 0.16, 0.10)
        ctx.set_line_width(stroke_w)
        ctx.arc(cx, cy, radius, 0.0, 2.0 * math.pi)
        ctx.stroke()

        # Active arc or cleaning sweep
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        if self._cleaning:
            r, g, b = health_rgb("ok", self._dark)
            ctx.set_source_rgb(r, g, b)
            ctx.arc(cx, cy, radius, self._sweep_angle, self._sweep_angle + math.pi * 0.85)
            ctx.stroke()
        else:
            r, g, b = health_rgb("ok" if self._check_ticks > 0 else self._level, self._dark)
            ctx.set_source_rgb(r, g, b)
            start = -math.pi / 2.0
            frac = max(0.02, self._value / 100.0)
            ctx.arc(cx, cy, radius, start, start + frac * 2.0 * math.pi)
            ctx.stroke()

        # Center crisp numeric readout or completion checkmark
        if self._check_ticks > 0 and not self._cleaning:
            r, g, b = health_rgb("ok", self._dark)
            ctx.set_source_rgb(r, g, b)
            ctx.set_line_width(3.0)
            ctx.move_to(cx - 9.0, cy + 1.0)
            ctx.line_to(cx - 2.5, cy + 7.5)
            ctx.line_to(cx + 10.0, cy - 6.5)
            ctx.stroke()
            return

        txt_col = (0.95, 0.96, 0.98) if self._dark else (0.07, 0.09, 0.15)
        sub_col = (0.63, 0.66, 0.72) if self._dark else (0.35, 0.38, 0.44)

        main_txt = "..." if self._cleaning else f"{int(round(self._value))}%"
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(14.5)
        ext = ctx.text_extents(main_txt)
        ctx.set_source_rgb(*txt_col)
        ctx.move_to(cx - ext.width / 2.0 - ext.x_bearing, cy + 1.5)
        ctx.show_text(main_txt)

        sub_txt = "LIMPIANDO" if self._cleaning else "RAM"
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(8.2 if self._cleaning else 9.0)
        sext = ctx.text_extents(sub_txt)
        ctx.set_source_rgb(*sub_col)
        ctx.move_to(cx - sext.width / 2.0 - sext.x_bearing, cy + 13.5)
        ctx.show_text(sub_txt)

