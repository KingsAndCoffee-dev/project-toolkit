"""Tests for gate.py --fix / Next: hints and tree_check.py --fix."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GATE = ROOT / "tools" / "gate.py"
TREE = ROOT / "tools" / "tree_check.py"


class GateFixTests(unittest.TestCase):
    def test_gate_fix_repairs_and_reverifies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "gate.json").write_text(json.dumps({
                "steps": [{
                    "name": "marker",
                    "run": ["python3", "-c", "import pathlib, sys; sys.exit(0 if pathlib.Path('ok.txt').exists() else 1)"],
                    "fix": ["python3", "-c", "import pathlib; pathlib.Path('ok.txt').write_text('ok')"],
                }]
            }), encoding="utf-8")
            first = subprocess.run([sys.executable, str(GATE)], cwd=d, capture_output=True, text=True)
            self.assertEqual(first.returncode, 1)
            self.assertIn("Next:", first.stdout)
            self.assertIn("--fix marker", first.stdout)

            fixed = subprocess.run([sys.executable, str(GATE), "--fix"], cwd=d, capture_output=True, text=True)
            self.assertEqual(fixed.returncode, 0, fixed.stdout + fixed.stderr)
            self.assertIn("- fixed marker", fixed.stdout)
            self.assertTrue((d / ".toolkit/logs/marker.fix.log").is_file())

    def test_gate_prints_manual_hint_without_fix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "gate.json").write_text(json.dumps({
                "steps": [{
                    "name": "manual",
                    "run": ["python3", "-c", "import sys; sys.exit(1)"],
                    "hint": "Review and approve manually",
                }]
            }), encoding="utf-8")
            res = subprocess.run([sys.executable, str(GATE), "--fix"], cwd=d, capture_output=True, text=True)
            self.assertEqual(res.returncode, 1)
            self.assertIn("manual: Review and approve manually", res.stdout)

    def test_tree_check_fix_removes_stray_but_keeps_secret(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=d, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=d, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=d, check=True)
            (d / "a.txt").write_text("hello\n", encoding="utf-8")
            subprocess.run(["git", "add", "a.txt"], cwd=d, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=d, check=True)

            (d / "notes.bak").write_text("stray", encoding="utf-8")
            (d / ".env").write_text("SECRET=1", encoding="utf-8")

            res = subprocess.run([sys.executable, str(TREE), "--fix"], cwd=d, capture_output=True, text=True)
            self.assertFalse((d / "notes.bak").exists())
            self.assertTrue((d / ".env").exists())
            self.assertEqual(res.returncode, 1)
            self.assertIn(".env", res.stdout)


if __name__ == "__main__":
    unittest.main()
