"""Tests for tools/settings.py: defaults, validation, persistence, and reset."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

TOOLKIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLKIT / "tools"))

import settings  # noqa: E402


class SettingsTests(unittest.TestCase):
    def test_defaults_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "settings.json"
            data = settings.load_settings(p)
            self.assertEqual(data["updates"]["mode"], "manual")
            self.assertTrue(data["ui"]["auto_open_browser"])

            settings.set_value("updates.mode", "notify", p)
            settings.set_value("ui.auto_open_browser", "false", p)
            reloaded = settings.load_settings(p)
            self.assertEqual(reloaded["updates"]["mode"], "notify")
            self.assertFalse(reloaded["ui"]["auto_open_browser"])

    def test_validation_rejects_bad_keys_and_choices(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "settings.json"
            with self.assertRaises(KeyError):
                settings.set_value("nope.key", "x", p)
            with self.assertRaises(ValueError):
                settings.set_value("updates.mode", "auto_danger", p)
            with self.assertRaises(ValueError):
                settings.set_value("ui.auto_open_browser", "maybe", p)

    def test_cli_show_set_get_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("TOOLKIT_SETTINGS")
            os.environ["TOOLKIT_SETTINGS"] = str(Path(tmp) / "s.json")
            try:
                self.assertEqual(settings.main(["set", "gates.default_mode", "fast"]), 0)
                self.assertEqual(settings.load_settings()["gates"]["default_mode"], "fast")
                self.assertEqual(settings.main(["reset"]), 0)
                self.assertEqual(settings.load_settings()["gates"]["default_mode"], "full")
            finally:
                if old is None:
                    os.environ.pop("TOOLKIT_SETTINGS", None)
                else:
                    os.environ["TOOLKIT_SETTINGS"] = old


if __name__ == "__main__":
    unittest.main()
