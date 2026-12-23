"""Approved leader wrappers: help works, missing CLIs fail clearly, nothing is installed."""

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
    ("axe_core.py", ("http://127.0.0.1:9/",)),
    ("pa11y_check.py", ("http://127.0.0.1:9/",)),
    ("html_validate.py", ("index.html",)),
    ("markuplint_check.py", ("index.html",)),
    ("backstop_check.py", ("test", "--config", "backstop.json")),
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


class DesignLeadersTests(unittest.TestCase):
    def test_help_exits_zero(self) -> None:
        for name, _args in WRAPPERS:
            with self.subTest(tool=name):
                done = run(name, "--help")
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                self.assertIn("Does not install", done.stdout)

    def test_missing_cli_fails_without_installing(self) -> None:
        env = os.environ.copy()
        env["PATH"] = "/usr/bin:/bin"
        with tempfile.TemporaryDirectory() as tmp:
            env["HOME"] = tmp
            for name, args in WRAPPERS:
                with self.subTest(tool=name):
                    done = run(name, *args, env=env)
                    self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
                    self.assertIn("not installed", done.stdout)
                    self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_pa11y_uses_htmlcs_runner(self) -> None:
        text = (TOOLS / "pa11y_check.py").read_text(encoding="utf-8")
        self.assertIn('"htmlcs"', text)
        self.assertNotIn("--runner\", \"axe\"", text)
        self.assertNotIn("--runner axe", text)


if __name__ == "__main__":
    unittest.main()
