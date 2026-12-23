"""Approved design-tool wrappers: help works, missing CLIs fail clearly, nothing is installed."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
PY = sys.executable
WRAPPERS = [
    "equal_access.py",
    "renderlint.py",
    "lighthouse_ci.py",
    "linkinator_check.py",
    "openseo_check.py",
]


def run(name: str, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [PY, str(TOOLS / name), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )


class DesignWinnersTests(unittest.TestCase):
    def test_help_exits_zero(self) -> None:
        for name in WRAPPERS:
            with self.subTest(tool=name):
                done = run(name, "--help")
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                self.assertIn("Does not install", done.stdout)

    def test_missing_cli_fails_without_installing(self) -> None:
        env = os.environ.copy()
        env["PATH"] = "/usr/bin:/bin"
        env.pop("OPENSEO_BIN", None)
        with tempfile.TemporaryDirectory() as tmp:
            env["HOME"] = tmp
            for name in WRAPPERS:
                with self.subTest(tool=name):
                    done = run(name, "http://127.0.0.1:9/", env=env)
                    self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
                    self.assertIn("not installed", done.stdout)
                    self.assertEqual(list(Path(tmp).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
