"""gate.py must run a local program through its symlink, not the resolved target, and record a push marker.

A venv's bin/python is a symlink; resolving it skips the venv and loses its packages.
Run: python3 -m unittest tests/gate_test.py
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATE = Path(__file__).resolve().parent.parent / "tools" / "gate.py"


def run_gate(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GATE), *args], cwd=root, capture_output=True, text=True)


class GateTests(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "symlinks need privileges on Windows")
    def test_runs_program_through_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "real.sh"
            target.write_text('#!/bin/sh\necho "$0"\n', encoding="utf-8")
            target.chmod(0o755)
            (root / "bin").mkdir()
            (root / "bin" / "link.sh").symlink_to(target)
            (root / "gate.json").write_text(json.dumps({"steps": [{"name": "link", "run": ["bin/link.sh"]}]}), encoding="utf-8")
            done = run_gate(root)
            log = (root / ".toolkit/logs/link.log").read_text(encoding="utf-8").strip()
            self.assertEqual(done.returncode, 0)
            self.assertTrue(log.endswith("bin/link.sh"), log)

    def test_marker_records_full_pass_and_partial_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            steps = [{"name": "ok", "fast": True, "run": [sys.executable, "-c", "pass"]},
                     {"name": "slow", "run": [sys.executable, "-c", "pass"]}]
            (root / "gate.json").write_text(json.dumps({"steps": steps}), encoding="utf-8")
            run_gate(root)
            marker = json.loads((root / ".toolkit/last-gate.json").read_text(encoding="utf-8"))
            self.assertTrue(marker["full"] and marker["passed"])
            run_gate(root, "--fast")
            marker = json.loads((root / ".toolkit/last-gate.json").read_text(encoding="utf-8"))
            self.assertFalse(marker["full"])


if __name__ == "__main__":
    unittest.main()
