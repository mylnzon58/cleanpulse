#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/cleanpulse"
BIN_LINK="$HOME/.local/bin/cleanpulse"
ICON_FILE="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps/cleanpulse.svg"
DESKTOP_FILE="${XDG_DATA_HOME:-$HOME/.local/share}/applications/cleanpulse.desktop"
AUTOSTART_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/autostart/cleanpulse.desktop"

pkill -TERM -f "cleanpulse/ui/[a]pp.py" 2>/dev/null || true
rm -rf "$APP_DIR" "$BIN_LINK" "$ICON_FILE" "$DESKTOP_FILE" "$AUTOSTART_FILE"
update-desktop-database "${XDG_DATA_HOME:-$HOME/.local/share}/applications" 2>/dev/null || true

echo "CleanPulse removed."
