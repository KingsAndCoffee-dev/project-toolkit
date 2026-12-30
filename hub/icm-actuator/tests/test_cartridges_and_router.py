from __future__ import annotations

import unittest
from unittest import mock
from pathlib import Path

from icm_actuator.cartridges import load_cartridges, route_cartridges, validate_cartridge_dict

ROOT = Path(__file__).resolve().parent.parent
CARTRIDGES_DIR = ROOT / "cartridges"


class TestCartridgesAndRouter(unittest.TestCase):
    def test_all_starter_cartridges_load_cleanly(self) -> None:
        reg = load_cartridges(CARTRIDGES_DIR)
        self.assertGreaterEqual(len(reg), 9)
        for name in ("file_list", "file_read", "file_write", "git_status", "shell_run", "http_request", "icm_check_writer"):
            self.assertIn(name, reg)

    def test_invalid_cartridge_rejected(self) -> None:
        bad = {"name": "BAD NAME", "summary": "", "executor": "magic", "risk": "yolo", "keywords": [], "args": {}}
        errors = validate_cartridge_dict(bad)
        self.assertGreaterEqual(len(errors), 4)

    def test_tier0_router_picks_relevant_tools(self) -> None:
        reg = load_cartridges(CARTRIDGES_DIR)

        top_files = [c.name for c, _ in route_cartridges("list files in ./cartridges", reg, top_k=3)]
        self.assertEqual(top_files[0], "file_list")

        top_git = [c.name for c, _ in route_cartridges("check git diff in this repo", reg, top_k=3)]
        self.assertEqual(top_git[0], "git_status")

        top_http = [c.name for c, _ in route_cartridges("fetch json from https://example.com/api", reg, top_k=3)]
        self.assertEqual(top_http[0], "http_request")

        with mock.patch("sys.platform", "darwin"):  # macOS tools are hidden on Windows
            top_shortcut = [c.name for c, _ in route_cartridges("trigger apple shortcut 'Morning Brief'", reg, top_k=3)]
        self.assertEqual(top_shortcut[0], "macos_shortcut")


if __name__ == "__main__":
    unittest.main()
