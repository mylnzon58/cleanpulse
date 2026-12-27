#!/usr/bin/env python3
"""End-to-end tests for CleanPulse UI helpers, glass gadget stylesheet, tray, and Rust CoreBridge IPC."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ui"))

import bridge  # noqa: E402
import fmt  # noqa: E402
import theme  # noqa: E402


class TestFormattersAndTheme(unittest.TestCase):
    def test_fmt_bytes(self):
        self.assertEqual(fmt.fmt_bytes(0), "0 B")
        self.assertEqual(fmt.fmt_bytes(512), "512 B")
        self.assertEqual(fmt.fmt_bytes(2048), "2 KB")
        self.assertEqual(fmt.fmt_bytes(5 * 1024 * 1024), "5.0 MB")
        self.assertEqual(fmt.fmt_bytes(2 * 1024 * 1024 * 1024), "2.00 GB")

    def test_glass_gadget_css_is_frameless_and_translucent(self):
        self.assertIn("background-color: transparent;", theme.APP_CSS)
        self.assertIn(".cp-shell", theme.APP_CSS)
        self.assertIn("rgba(", theme.APP_CSS)
        self.assertIn("window.cp-window.dark .cp-shell", theme.APP_CSS)


class TestRustCoreBridge(unittest.TestCase):
    def setUp(self):
        self.br = bridge.CoreBridge()

    def test_status_and_scan_json(self):
        st = self.br.status()
        self.assertIn("ram_pct", st)
        self.assertIn("disk_pct", st)
        self.assertIn(st["health_level"], ("ok", "warn", "high"))

        sc = self.br.scan()
        self.assertIn("total_bytes", sc)
        self.assertEqual(len(sc["categories"]), 4)

    def test_dry_run_clean_safe(self):
        rep = self.br.clean(["apps", "tmp"], dry_run=True)
        self.assertIn("freed_bytes", rep)
        self.assertIn("removed_files", rep)

    def test_processes_and_protected_pid(self):
        pr = self.br.processes()
        self.assertIn("processes", pr)
        res = self.br.stop_process(1)
        self.assertFalse(res.get("ok", True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
