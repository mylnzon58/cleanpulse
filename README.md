# CleanPulse

Floating desktop cleaner and live RAM/CPU monitor for **Ubuntu 24.04**.

Built with a zero-dependency **Rust** core (`#![forbid(unsafe_code)]`, ~456 KB release binary) and a thin **GTK4 + Cairo** translucent gadget that stays in the Ubuntu top bar tray (`StatusNotifierItem`).

## Features

- **1-click cache & temp cleanup** with a synthesized harmonic chime (PipeWire / PulseAudio)
- **Strict safety boundaries (POLA)**: cleans only browser caches under `~/.cache`, regenerable app caches, idle user files in `/tmp` (+10 min), and Trash — never touches passwords, cookies, browser history, symlinks, sockets, or lock files
- **Live monitor & process control**: reads `/proc` + Linux PSI directly; flags zombies, stalled, or high-RAM user processes with safe `SIGTERM` stopping (desktop services protected)
- **Floating translucent gadget**: frameless smoked dark or frosted light glass, always-on-top toggle, sticky across workspaces, hidden from Dock/Alt+Tab
- **Background tray daemon**: shows live `RAM XX%` in the Ubuntu top bar with quick clean, toggle visibility, theme/sound switches, and optional login autostart

## Requirements (Ubuntu 24.04)

```bash
sudo apt install -y python3-gi python3-cairo gir1.2-gtk-4.0 gir1.2-notify-0.7
```

Rust (`cargo`) is required to compile `core/`.

## Install

```bash
git clone https://github.com/mylnzon58/cleanpulse.git
cd cleanpulse
./install.sh
```

Run `cleanpulse` (or open **CleanPulse** from the app menu). To remove: `./uninstall.sh`.

## CLI Usage

The Rust engine works standalone without the GUI:

```bash
./core/target/release/cleanpulse-core status
./core/target/release/cleanpulse-core scan
./core/target/release/cleanpulse-core clean --dry-run
./core/target/release/cleanpulse-core processes
./core/target/release/cleanpulse-core chime
```

## Structure

```text
core/src/
  safety.rs     # path, symlink, lock, and credential guards
  rules.rs      # declarative cleanup categories
  cleaner.rs    # scanner and cleaner
  telemetry.rs  # /proc + PSI metrics
  processes.rs  # user process inspector + safe SIGTERM
  audio.rs      # stereo 44.1 kHz WAV chime synthesizer
  json.rs       # JSON IPC serializer
  main.rs       # CLI dispatcher and unit tests

ui/
  app.py        # single-instance app, prefs, autostart
  bridge.py     # async IPC adapter to cleanpulse-core
  floating.py   # X11/EWMH always-on-top, sticky, skip-taskbar
  tray.py       # D-Bus StatusNotifierItem + DBusMenu top bar tray
  gauge.py      # Cairo circular RAM gauge
  drawer.py     # Limpieza + Procesos tabs
  theme.py      # GTK4 theme isolation + glass CSS
  fmt.py        # byte/status formatting helpers
```

## Tests

```bash
cd core && cargo clippy --all-targets -- -D warnings && cargo test --locked
cd .. && python3 tests/test_cleanpulse.py
```

## License

MIT — see [LICENSE](LICENSE).
