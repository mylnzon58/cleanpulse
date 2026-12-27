"""Host GTK4 theme isolation and translucent frosted-glass desktop gadget stylesheet."""

from __future__ import annotations

import os
from pathlib import Path

APP_CSS = """
/* === TRANSPARENT FRAMELESS FLOATING GADGET CANVAS === */
window.cp-window {
  background-color: transparent;
  background-image: none;
  box-shadow: none;
  border: none;
  color: #0f172a;
}
window.cp-window label { color: #0f172a; }
window.cp-window .cp-muted { color: #475569; font-size: 11.5px; }
window.cp-window .cp-headline { color: #0f172a; font-size: 14.5px; font-weight: 700; }
window.cp-window .cp-size { color: #0f172a; font-size: 12px; font-weight: 700; }
window.cp-window .cp-brand { color: #334155; font-size: 11px; font-weight: 700; letter-spacing: 0.6px; }

/* === LIGHT FROSTED GLASS SHELL (DEFAULT) === */
.cp-shell {
  margin: 10px 12px 14px 12px;
  border-radius: 20px;
  background-color: rgba(248, 250, 252, 0.84);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: 0 10px 26px rgba(15, 23, 42, 0.16), 0 1px 2px rgba(15, 23, 42, 0.08);
}

.cp-drag-bar {
  padding: 6px 12px 2px 14px;
}

.cp-dot {
  min-width: 7px;
  min-height: 7px;
  border-radius: 99px;
  background-color: #0d9488;
}
.cp-dot.warn { background-color: #d97706; }
.cp-dot.high { background-color: #dc2626; }

.cp-widget-card {
  padding: 6px 14px 12px 14px;
}

button.cp-icon-btn {
  border-radius: 8px;
  min-width: 24px;
  min-height: 24px;
  padding: 0;
  background: transparent;
  background-image: none;
  border: none;
  box-shadow: none;
  color: #475569;
}
button.cp-icon-btn:hover { background-color: rgba(15, 23, 42, 0.08); color: #0f172a; }
button.cp-icon-btn.active { background-color: rgba(13, 148, 136, 0.16); color: #0f766e; }

button.cp-primary {
  border-radius: 12px;
  padding: 8px 15px;
  min-height: 36px;
  background-color: #0f172a;
  background-image: none;
  border: 1px solid rgba(255, 255, 255, 0.16);
  box-shadow: 0 3px 10px rgba(15, 23, 42, 0.18);
  color: #ffffff;
  font-size: 12.5px;
  font-weight: 700;
}
button.cp-primary > label { color: #ffffff; }
button.cp-primary:hover { background-color: #1e293b; }
button.cp-primary:disabled { background-color: #94a3b8; box-shadow: none; }

button.cp-secondary {
  border-radius: 9px;
  padding: 5px 11px;
  min-height: 28px;
  background-color: rgba(255, 255, 255, 0.72);
  background-image: none;
  border: 1px solid rgba(148, 163, 184, 0.45);
  box-shadow: none;
  color: #0f172a;
  font-size: 12px;
  font-weight: 600;
}
button.cp-secondary > label { color: #0f172a; }
button.cp-secondary:hover { background-color: rgba(255, 255, 255, 0.94); }

button.cp-danger {
  border-radius: 7px;
  padding: 3px 9px;
  min-height: 24px;
  background-color: rgba(254, 226, 226, 0.85);
  background-image: none;
  border: 1px solid rgba(248, 113, 113, 0.55);
  box-shadow: none;
  color: #b91c1c;
  font-size: 11.5px;
  font-weight: 600;
}
button.cp-danger > label { color: #b91c1c; }
button.cp-danger:hover { background-color: rgba(254, 202, 202, 0.95); }

.cp-drawer {
  background-color: rgba(241, 245, 249, 0.65);
  border-top: 1px solid rgba(148, 163, 184, 0.28);
  border-radius: 0 0 19px 19px;
  padding: 10px 14px 13px 14px;
}

.cp-row-card {
  background-color: rgba(255, 255, 255, 0.78);
  border: 1px solid rgba(203, 213, 225, 0.75);
  border-radius: 10px;
  padding: 8px 10px;
}

.cp-badge-warn {
  background-color: rgba(254, 243, 199, 0.92);
  color: #92400e;
  border: 1px solid rgba(245, 158, 11, 0.45);
  border-radius: 5px;
  padding: 1px 6px;
  font-size: 10.5px;
  font-weight: 700;
}

.cp-status-strip {
  background-color: rgba(255, 255, 255, 0.75);
  border: 1px solid rgba(203, 213, 225, 0.75);
  border-radius: 9px;
  padding: 6px 10px;
  font-size: 11.5px;
  color: #334155;
}

window.cp-window stackswitcher button {
  background-color: rgba(255, 255, 255, 0.70);
  background-image: none;
  border: 1px solid rgba(148, 163, 184, 0.42);
  box-shadow: none;
  color: #334155;
  min-height: 28px;
}
window.cp-window stackswitcher button > label { color: #334155; font-size: 12px; font-weight: 600; }
window.cp-window stackswitcher button:hover { background-color: rgba(255, 255, 255, 0.92); }
window.cp-window stackswitcher button:checked {
  background-color: #0f172a;
  border-color: #0f172a;
  color: #ffffff;
}
window.cp-window stackswitcher button:checked > label { color: #ffffff; }

/* === DARK SMOKED GLASS GADGET (OPTIONAL 1-CLICK TOGGLE) === */
window.cp-window.dark { color: #f8fafc; }
window.cp-window.dark label { color: #f8fafc; }
window.cp-window.dark .cp-muted { color: #cbd5e1; }
window.cp-window.dark .cp-headline,
window.cp-window.dark .cp-size { color: #f8fafc; }
window.cp-window.dark .cp-brand { color: #cbd5e1; }

window.cp-window.dark .cp-shell {
  background-color: rgba(17, 21, 28, 0.80);
  border: 1px solid rgba(255, 255, 255, 0.16);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.48), 0 1px 2px rgba(0, 0, 0, 0.30);
}

window.cp-window.dark button.cp-icon-btn { color: #cbd5e1; }
window.cp-window.dark button.cp-icon-btn:hover { background-color: rgba(255, 255, 255, 0.11); color: #ffffff; }
window.cp-window.dark button.cp-icon-btn.active { background-color: rgba(45, 212, 191, 0.22); color: #5eead4; }

window.cp-window.dark button.cp-primary {
  background-color: #14b8a6;
  border-color: rgba(255, 255, 255, 0.22);
  box-shadow: 0 3px 12px rgba(20, 184, 166, 0.28);
  color: #042f2e;
}
window.cp-window.dark button.cp-primary > label { color: #042f2e; }
window.cp-window.dark button.cp-primary:hover { background-color: #2dd4bf; }

window.cp-window.dark button.cp-secondary {
  background-color: rgba(255, 255, 255, 0.08);
  border-color: rgba(255, 255, 255, 0.15);
  color: #f1f5f9;
}
window.cp-window.dark button.cp-secondary > label { color: #f1f5f9; }
window.cp-window.dark button.cp-secondary:hover { background-color: rgba(255, 255, 255, 0.14); }

window.cp-window.dark button.cp-danger {
  background-color: rgba(127, 29, 29, 0.55);
  border-color: rgba(248, 113, 113, 0.45);
  color: #fecaca;
}
window.cp-window.dark button.cp-danger > label { color: #fecaca; }

window.cp-window.dark .cp-drawer {
  background-color: rgba(10, 13, 18, 0.52);
  border-top-color: rgba(255, 255, 255, 0.10);
}
window.cp-window.dark .cp-row-card,
window.cp-window.dark .cp-status-strip {
  background-color: rgba(30, 35, 45, 0.72);
  border-color: rgba(255, 255, 255, 0.10);
  color: #e2e8f0;
}
window.cp-window.dark .cp-badge-warn {
  background-color: rgba(120, 53, 15, 0.72);
  border-color: rgba(245, 158, 11, 0.45);
  color: #fde68a;
}

window.cp-window.dark stackswitcher button {
  background-color: rgba(30, 35, 45, 0.70);
  border-color: rgba(255, 255, 255, 0.12);
  color: #cbd5e1;
}
window.cp-window.dark stackswitcher button > label { color: #cbd5e1; }
window.cp-window.dark stackswitcher button:hover { background-color: rgba(255, 255, 255, 0.12); }
window.cp-window.dark stackswitcher button:checked {
  background-color: #f1f5f9;
  border-color: #f1f5f9;
  color: #0f172a;
}
window.cp-window.dark stackswitcher button:checked > label { color: #0f172a; }
"""


def isolate_gtk_theme() -> None:
    """Prevents third-party ~/.config/gtk-4.0/gtk.css from overriding CleanPulse contrast."""
    iso_dir = Path.home() / ".cache" / "cleanpulse" / "gtk4-env"
    iso_dir.mkdir(parents=True, exist_ok=True)
    os.environ["XDG_CONFIG_HOME"] = str(iso_dir)
    os.environ["GTK_THEME"] = "Adwaita:light"
    os.environ.pop("GTK_DATA_PREFIX", None)
