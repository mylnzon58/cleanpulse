"""IPC adapter bridging the GTK4 presentation layer to the pure-Rust `cleanpulse-core` binary."""

from __future__ import annotations

import json
import subprocess
import threading
from pathlib import Path
from typing import Any, Callable


class CoreBridge:
    """Single gateway to `cleanpulse-core`. All heavy I/O runs off the GTK main thread."""

    def __init__(self, binary_path: Path | None = None):
        root = Path(__file__).resolve().parents[1]
        if binary_path is not None:
            self.bin_path = binary_path
        else:
            installed = root / "bin" / "cleanpulse-core"
            dev = root / "core" / "target" / "release" / "cleanpulse-core"
            self.bin_path = installed if installed.exists() else dev

    def _call(self, args: list[str], timeout: float = 15.0) -> dict[str, Any]:
        proc = subprocess.run(
            [str(self.bin_path), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        raw = (proc.stdout or "").strip()
        if not raw:
            return {"ok": False, "message": (proc.stderr or "Sin respuesta del motor").strip()}
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            return {"ok": False, "message": f"JSON invalido del motor: {exc}"}

    def status(self) -> dict[str, Any]:
        return self._call(["status"], timeout=5.0)

    def scan(self) -> dict[str, Any]:
        return self._call(["scan"], timeout=20.0)

    def clean(self, categories: list[str] | None = None, dry_run: bool = False) -> dict[str, Any]:
        args = ["clean"]
        if dry_run:
            args.append("--dry-run")
        if categories is not None:
            args.append("--only=" + ",".join(categories))
        return self._call(args, timeout=30.0)

    def processes(self) -> dict[str, Any]:
        return self._call(["processes"], timeout=5.0)

    def stop_process(self, pid: int) -> dict[str, Any]:
        return self._call(["stop", str(pid)], timeout=5.0)

    def play_chime(self) -> dict[str, Any]:
        return self._call(["chime"], timeout=3.0)

    def run_async(
        self,
        fn: Callable[[], dict[str, Any]],
        on_done: Callable[[dict[str, Any]], None],
        idle_dispatch: Callable[[Callable[..., Any], Any], Any],
    ) -> None:
        """Executes `fn` on a daemon thread and posts the result back to the GTK main loop."""
        def worker() -> None:
            try:
                res = fn()
            except Exception as exc:
                res = {"ok": False, "message": str(exc)}
            idle_dispatch(on_done, res)

        threading.Thread(target=worker, daemon=True).start()

