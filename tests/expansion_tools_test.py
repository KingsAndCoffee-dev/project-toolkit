"""Unit tests for all 18 expansion tools (pass and fail cases)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
PY = sys.executable


def run_tool(name: str, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([PY, str(TOOLS / name), *args], cwd=cwd, capture_output=True, text=True)


class ExpansionToolsTests(unittest.TestCase):
    def test_agents_and_rules_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "AGENTS.md").write_text("short rules\n", encoding="utf-8")
            self.assertEqual(run_tool("token_budget.py", "--root", str(p), "--max", "100").returncode, 0)
            self.assertEqual(run_tool("token_budget.py", "--root", str(p), "--max", "1").returncode, 1)
            self.assertEqual(run_tool("context_pack.py", str(p / "AGENTS.md")).returncode, 0)
            self.assertEqual(run_tool("context_pack.py", str(p / "missing.md")).returncode, 1)
            self.assertEqual(run_tool("handoff_note.py", "--root", str(p), "--out", str(p / "H.md")).returncode, 0)
            self.assertTrue((p / "H.md").is_file())

    def test_project_structure_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "requirements.txt").write_text("requests==2.32.0\n", encoding="utf-8")
            self.assertEqual(run_tool("dep_audit.py", "--root", str(p)).returncode, 0)
            (p / "requirements.txt").write_text("requests\n", encoding="utf-8")
            self.assertEqual(run_tool("dep_audit.py", "--root", str(p)).returncode, 1)

            (p / ".gitkeep").write_text("", encoding="utf-8")
            (p / "app.lock").write_text("", encoding="utf-8")
            (p / ".DS_Store").write_text("", encoding="utf-8")
            (p / "desktop.ini").write_text("", encoding="utf-8")
            (p / "dist").mkdir()
            self.assertEqual(run_tool("dead_files.py", "--root", str(p)).returncode, 0)
            (p / "empty.txt").write_text("", encoding="utf-8")
            self.assertEqual(run_tool("dead_files.py", "--root", str(p)).returncode, 1)
            self.assertEqual(run_tool("dead_files.py", "--root", str(Path.home())).returncode, 1)

            self.assertEqual(run_tool("changelog_gen.py", "--root", str(p)).returncode, 1)

    def test_quality_gate_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "app.py").write_text("import os\nX = os.getenv('API_KEY')\n", encoding="utf-8")
            self.assertEqual(run_tool("complexity_check.py", "--root", str(p)).returncode, 0)
            self.assertEqual(run_tool("env_check.py", "--root", str(p)).returncode, 1)
            (p / ".env.example").write_text("API_KEY=changeme\n", encoding="utf-8")
            self.assertEqual(run_tool("env_check.py", "--root", str(p)).returncode, 0)

            self.assertEqual(run_tool("commit_msg_check.py", "feat: add new tool").returncode, 0)
            self.assertEqual(run_tool("commit_msg_check.py", "wip stuff").returncode, 1)

    def test_security_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            self.assertEqual(run_tool("license_check.py", "--root", str(p)).returncode, 1)
            (p / "LICENSE").write_text("MIT\n", encoding="utf-8")
            self.assertEqual(run_tool("license_check.py", "--root", str(p)).returncode, 0)

            self.assertEqual(run_tool("pii_scan.py", "--root", str(p)).returncode, 0)
            (p / "leak.txt").write_text("path=/Users/alice/secret\n", encoding="utf-8")
            self.assertEqual(run_tool("pii_scan.py", "--root", str(p)).returncode, 1)

            self.assertEqual(run_tool("perm_audit.py", "--root", str(p)).returncode, 0)

    def test_testing_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            self.assertEqual(run_tool("flaky_watch.py", "--runs", "2", "--", PY, "-c", "print(1)").returncode, 0)
            self.assertEqual(run_tool("smoke_check.py", "--expect", "ready", "--", PY, "-c", "print('ready')").returncode, 0)
            self.assertEqual(run_tool("smoke_check.py", "--expect", "missing", "--", PY, "-c", "print('ready')").returncode, 1)

            cov = p / "cov.json"
            cov.write_text(json.dumps({"percent": 85.0}), encoding="utf-8")
            self.assertEqual(run_tool("coverage_gate.py", str(cov), "--min", "80").returncode, 0)
            self.assertEqual(run_tool("coverage_gate.py", str(cov), "--min", "90").returncode, 1)

    def test_web_and_design_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            good = p / "good.html"
            good.write_text('<html lang="en"><body><img src="a.png" alt="ok"></body></html>', encoding="utf-8")
            bad = p / "bad.html"
            bad.write_text('<html><body><img src="a.png"></body></html>', encoding="utf-8")
            self.assertEqual(run_tool("a11y_check.py", str(good)).returncode, 0)
            self.assertEqual(run_tool("a11y_check.py", str(bad)).returncode, 1)

            (p / "small.png").write_bytes(b"x" * 100)
            self.assertEqual(run_tool("asset_budget.py", "--root", str(p), "--max-kb", "1").returncode, 0)

            (p / "doc.md").write_text("[ok](good.html)\n", encoding="utf-8")
            self.assertEqual(run_tool("link_check.py", "--root", str(p)).returncode, 0)
            (p / "doc.md").write_text("[bad](nope.html)\n", encoding="utf-8")
            self.assertEqual(run_tool("link_check.py", "--root", str(p)).returncode, 1)


if __name__ == "__main__":
    unittest.main()
