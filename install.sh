#!/usr/bin/env bash
# User-space installer for CleanPulse on Ubuntu 24.04 (no sudo required).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/cleanpulse"
BIN_DIR="$HOME/.local/bin"
ICON_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

echo "==> Building cleanpulse-core (Rust release, zero crates)..."
(cd "$ROOT/core" && cargo build --release --locked)

echo "==> Installing into $APP_DIR..."
rm -rf "$APP_DIR"
mkdir -p "$APP_DIR/bin" "$APP_DIR/ui" "$APP_DIR/assets" "$BIN_DIR" "$ICON_DIR" "$DESKTOP_DIR"

install -m 0755 "$ROOT/core/target/release/cleanpulse-core" "$APP_DIR/bin/cleanpulse-core"
install -m 0755 "$ROOT/cleanpulse" "$APP_DIR/cleanpulse"
cp "$ROOT"/ui/*.py "$APP_DIR/ui/"
install -m 0644 "$ROOT/assets/cleanpulse.svg" "$APP_DIR/assets/cleanpulse.svg"
install -m 0644 "$ROOT/assets/cleanpulse.svg" "$ICON_DIR/cleanpulse.svg"
ln -sf "$APP_DIR/cleanpulse" "$BIN_DIR/cleanpulse"

cat > "$DESKTOP_DIR/cleanpulse.desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=CleanPulse
GenericName=System Cleaner & Monitor
Comment=Floating system cleaner and RAM/CPU gadget for Ubuntu
Exec=$APP_DIR/cleanpulse
Icon=cleanpulse
Terminal=false
Categories=System;Monitor;
StartupNotify=true
EOF
chmod 0755 "$DESKTOP_DIR/cleanpulse.desktop"

gtk-update-icon-cache -f "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor" 2>/dev/null || true
update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true

echo "Done. Launch with: cleanpulse (or from your Ubuntu application menu)"
