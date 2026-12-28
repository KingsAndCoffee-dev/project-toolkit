"""Tests for tools/sweep_all.py: discovery, ranking, fast-step handling, and output."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLKIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLKIT / "tools"))

import sweep_all


def _make_repo(root: Path, name: str, agents: bool = True, index: bool = False) -> Path:
    repo = root / name
    repo.mkdir(parents=True, exist_ok=True)
    if agents:
        (repo / "AGENTS.md").write_text(f"# {name}\n", encoding="utf-8")
    if index:
        (repo / "icm").mkdir(exist_ok=True)
        (repo / "icm" / "INDEX.md").write_text("# Index\n", encoding="utf-8")
    return repo


class SweepAllTests(unittest.TestCase):
    def test_discovers_icm_repos_and_skips_hidden_and_worktrees(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            _make_repo(tmp_path, "alpha")
            _make_repo(tmp_path, "beta", agents=False, index=True)
            _make_repo(tmp_path, ".hidden")
            wt = _make_repo(tmp_path, "worktree-copy")
            (wt / ".git").write_text("gitdir: ../.git/worktrees/x\n", encoding="utf-8")
            (tmp_path / "plain-dir").mkdir()

            found = [p.name for p in sweep_all.discover_repos(tmp_path, skip=set(), only=set())]
            self.assertEqual(found, ["alpha", "beta"])

            filtered = [p.name for p in sweep_all.discover_repos(tmp_path, skip={"beta"}, only=set())]
            self.assertEqual(filtered, ["alpha"])

            only_beta = [p.name for p in sweep_all.discover_repos(tmp_path, skip=set(), only={"beta"})]
            self.assertEqual(only_beta, ["beta"])

    def test_ranks_gate_fail_above_open_icm_and_dirty_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo_fail = _make_repo(tmp_path, "z-fail")
            (repo_fail / "gate.json").write_text(json.dumps({
                "steps": [{"name": "boom", "fast": True, "run": ["python3", "-c", "import sys; sys.exit(1)"]}]
            }), encoding="utf-8")

            repo_open = _make_repo(tmp_path, "m-open")
            out_dir = repo_open / "icm" / "01" / "output"
            out_dir.mkdir(parents=True)
            (out_dir / "check.md").write_text("Status: fail\n", encoding="utf-8")

            repo_ok = _make_repo(tmp_path, "a-ok")
            (repo_ok / "gate.json").write_text(json.dumps({
                "steps": [{"name": "ok", "fast": True, "run": ["python3", "-c", "print('ok')"]}]
            }), encoding="utf-8")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = sweep_all.main(["--root", str(tmp_path), "--json"])
            self.assertEqual(code, 1)

            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["status"], "fail")
            names = [r["name"] for r in payload["repos"]]
            self.assertEqual(names, ["z-fail", "m-open", "a-ok"])
            self.assertEqual(payload["repos"][0]["priority"], "P1")
            self.assertEqual(payload["repos"][0]["failed_steps"], ["boom"])
            self.assertEqual(payload["repos"][1]["priority"], "P2")
            self.assertEqual(payload["repos"][2]["priority"], "OK")

    def test_no_fast_steps_is_not_counted_as_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _make_repo(tmp_path, "slow-only")
            (repo / "gate.json").write_text(json.dumps({
                "steps": [{"name": "slow", "fast": False, "run": ["python3", "-c", "import sys; sys.exit(1)"]}]
            }), encoding="utf-8")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = sweep_all.main(["--root", str(tmp_path), "--json"])
            self.assertEqual(code, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["repos"][0]["gate_status"], "no-fast-steps")
            self.assertEqual(payload["repos"][0]["priority"], "OK")

    def test_markdown_output_and_out_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            _make_repo(tmp_path, "alpha")
            report_path = tmp_path / "out" / "sweep.md"

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = sweep_all.main(["--root", str(tmp_path), "--no-gate", "--out", str(report_path)])
            self.assertEqual(code, 0)
            summary_line = buf.getvalue().strip()
            self.assertIn("1 repos", summary_line)
            self.assertIn("Status: pass", summary_line)

            content = report_path.read_text(encoding="utf-8")
            self.assertIn("# Sweep Report", content)
            self.assertIn("| Pri | Repo | Gate | Failed steps | Git | ICM |", content)
            self.assertIn("`alpha`", content)
            self.assertIn("Status: pass", content)


if __name__ == "__main__":
    unittest.main()
