"""Pure formatting and semantic state helpers (DRY single source of truth for UI)."""

from __future__ import annotations


def fmt_bytes(num_bytes: int) -> str:
    b = max(0, int(num_bytes))
    if b < 1024:
        return f"{b} B"
    if b < 1024 * 1024:
        return f"{b / 1024:.0f} KB"
    if b < 1024 * 1024 * 1024:
        return f"{b / (1024 * 1024):.1f} MB"
    return f"{b / (1024 * 1024 * 1024):.2f} GB"


def fmt_mb(mb: float) -> str:
    if mb >= 1024.0:
        return f"{mb / 1024.0:.1f} GB"
    return f"{mb:.0f} MB"


def health_rgb(level: str, dark: bool) -> tuple[float, float, float]:
    """Returns crisp, high-contrast semantic RGB tuple (0..1) for Cairo vector rendering."""
    if level == "high":
        return (0.94, 0.33, 0.31) if dark else (0.86, 0.15, 0.15)
    if level == "warn":
        return (0.96, 0.62, 0.04) if dark else (0.85, 0.47, 0.02)
    return (0.18, 0.83, 0.75) if dark else (0.05, 0.58, 0.53)


def health_headline(status: dict, junk_bytes: int) -> str:
    level = status.get("health_level", "ok")
    if level == "high":
        return "Sistema saturado"
    if junk_bytes >= 150 * 1024 * 1024:
        return f"{fmt_bytes(junk_bytes)} limpiables"
    if level == "warn":
        return "Carga moderada"
    return "Sistema óptimo"
