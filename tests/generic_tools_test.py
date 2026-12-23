"""Cross-platform unit tests for the generalized toolkit tools (Windows, macOS, Linux)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"


def run_tool(script: str, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(TOOLS / script), *args],
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def git_init(repo: Path) -> None:
    subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True, capture_output=True)


class GenericToolsTests(unittest.TestCase):
    def test_gate_fast_and_step_filter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root / "gate.json"
            cfg.write_text(json.dumps({
                "steps": [
                    {"name": "quick-ok", "fast": True, "run": ["python3", "-c", "print('fast')"]},
                    {"name": "slow-fail", "fast": False, "run": ["python3", "-c", "import sys; sys.exit(1)"]},
                ]
            }), encoding="utf-8")
            fast = run_tool("gate.py", "--fast", cwd=root)
            self.assertEqual(fast.returncode, 0, fast.stdout + fast.stderr)
            self.assertIn("pass quick-ok", fast.stdout)
            self.assertNotIn("slow-fail", fast.stdout)

            only = run_tool("gate.py", "quick-ok", cwd=root)
            self.assertEqual(only.returncode, 0, only.stdout + only.stderr)

            bad = run_tool("gate.py", "missing-step", cwd=root)
            self.assertEqual(bad.returncode, 1)

    def test_folder_map_sync_skip_and_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dev = root / "workspace"
            (dev / "alpha" / "stage1" / "output").mkdir(parents=True)
            (dev / "alpha" / "AGENTS.md").write_text("# Alpha\n", encoding="utf-8")
            (dev / "alpha" / "stage1" / "output" / "check.md").write_text("Status: pass\n", encoding="utf-8")
            (dev / "skipme").mkdir(parents=True)
            (dev / "skipme" / "AGENTS.md").write_text("# Skip\n", encoding="utf-8")
            fmap = root / "FOLDER-MAP.md"
            fmap.write_text("# Map\n<!-- ICM-AUTO:START -->\nold\n<!-- ICM-AUTO:END -->\n", encoding="utf-8")

            res = run_tool("folder_map_sync.py", "--map", str(fmap), "--root", str(dev), "--skip", "skipme", "--write")
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            text = fmap.read_text(encoding="utf-8")
            self.assertIn("alpha", text)
            self.assertIn("1 pass", text)
            self.assertNotIn("skipme", text)

    def test_safe_push_branch_guard_and_non_tty_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            git_init(repo)
            (repo / "a.txt").write_text("hi\n", encoding="utf-8")
            subprocess.run(["git", "add", "a.txt"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=repo, check=True, capture_output=True)

            wrong = run_tool("safe_push.py", "--repo", str(repo), "--branch", "release", "--skip-gate")
            self.assertEqual(wrong.returncode, 1)
            self.assertIn("expected 'release'", wrong.stderr)

            non_tty = run_tool("safe_push.py", "--repo", str(repo), "--skip-gate")
            self.assertEqual(non_tty.returncode, 1)
            self.assertIn("interactive confirmation", non_tty.stderr)

    def test_merge_check_local_merge_and_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            git_init(repo)
            (repo / "base.txt").write_text("base\n", encoding="utf-8")
            (repo / "gate.json").write_text(
                json.dumps({"steps": [{"name": "ok", "run": ["python3", "-c", "print('ok')"]}]}),
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "base"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["git", "switch", "-c", "feature"], cwd=repo, check=True, capture_output=True)
            (repo / "feat.txt").write_text("feat\n", encoding="utf-8")
            (repo / "runtime.dll").write_bytes(b"binary")
            subprocess.run(["git", "add", "feat.txt"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "feat"], cwd=repo, check=True, capture_output=True)

            res = run_tool("merge_check.py", "--repo", str(repo), "--base", "main", "--remote", "")
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            branch = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
            self.assertEqual(branch, "feature")
            self.assertTrue((repo / "feat.txt").is_file())
            self.assertTrue((repo / "runtime.dll").is_file())
            log = (repo / ".toolkit" / "merge-log.md").read_text(encoding="utf-8")
            self.assertIn("all tests pass", log)

    def test_rules_court_list_and_vote_apply(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = root / "AI-RULES.md"
            rules.write_text("# Shared Rules\n", encoding="utf-8")
            (root / "AGENTS.md").write_text("# Local rules\nAlways test.\n", encoding="utf-8")
            state_dir = root / "state"
            state_dir.mkdir()
            (state_dir / "state.json").write_text(json.dumps([
                {"id": "S1", "rule": "Keep functions short.", "category": "code", "source": "AGENTS.md", "why": "clarity",
                 "votes": {"Claude": ["ADD", "good"], "Gemini": ["ADD", "good"]}},
                {"id": "S2", "rule": "Auto push without asking.", "category": "git", "source": "AGENTS.md", "why": "speed",
                 "votes": {"Claude": ["ADD", "ok"], "Gemini": ["ADD", "ok"]}},
            ]), encoding="utf-8")
            votes = root / "votes.json"
            votes.write_text(json.dumps([
                {"id": "S1", "vote": "ADD", "reason": "clear"},
                {"id": "S2", "vote": "ADD", "reason": "fast"},
            ]), encoding="utf-8")

            listed = run_tool("rules_court.py", "--rules", str(rules), "--root", str(root), "--list")
            self.assertEqual(listed.returncode, 0)
            self.assertIn("AGENTS.md", listed.stdout)

            applied = run_tool("rules_court.py", "--rules", str(rules), "--state-dir", str(state_dir),
                               "--apply-votes", str(votes), "--reviewer", "Grok")
            self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
            self.assertEqual(rules.read_text(encoding="utf-8"), "# Shared Rules\n")  # advisory: votes alone change nothing
            auto = run_tool("rules_court.py", "--rules", str(rules), "--state-dir", str(state_dir), "--apply-votes", str(votes),
                            "--reviewer", "Grok", "--auto-apply")
            self.assertEqual(auto.returncode, 0, auto.stdout + auto.stderr)
            updated_rules = rules.read_text(encoding="utf-8")
            self.assertIn("Keep functions short.", updated_rules)
            self.assertNotIn("Auto push without asking.", updated_rules)
            report = (state_dir / "suggestions.md").read_text(encoding="utf-8")
            self.assertIn("S2: NEEDS HUMAN REVIEW", report)

    def test_todo_batch_prunes_only_passed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            todo = root / "TODO.md"
            todo.write_text("- [ ] Task A\n- [ ] Task B\n", encoding="utf-8")
            cfg = root / "tasks.json"
            cfg.write_text(json.dumps({
                "tasks": [
                    {"name": "a", "run": ["python3", "-c", "print('ok')"], "todo_match": "Task A"},
                    {"name": "b", "run": ["python3", "-c", "import sys; sys.exit(1)"], "todo_match": "Task B"},
                ]
            }), encoding="utf-8")

            res = run_tool("todo_batch.py", str(cfg), "--todo", str(todo), "--log-dir", str(root / "logs"), "--done-dir", str(root / "done"))
            self.assertEqual(res.returncode, 1)
            remaining = todo.read_text(encoding="utf-8")
            self.assertNotIn("Task A", remaining)
            self.assertIn("Task B", remaining)

    def test_gemini_cli_privacy_and_image_guards(self) -> None:
        priv = run_tool("gemini_cli.py", "research", "check my SSN 123-45-6789")
        self.assertEqual(priv.returncode, 3)
        self.assertIn("Blocked", priv.stderr)

        img = run_tool("gemini_cli.py", "image", "a coffee mug")
        self.assertEqual(img.returncode, 4)
        self.assertIn("Refused", img.stderr)

    def test_every_cli_answers_help_without_running(self) -> None:
        clis = [p.name for p in sorted(TOOLS.glob("*.py")) if '__name__ == "__main__"' in p.read_text(encoding="utf-8")]
        with tempfile.TemporaryDirectory() as tmp:
            for name in clis:
                with self.subTest(tool=name):
                    res = subprocess.run([sys.executable, str(TOOLS / name), "--help"], cwd=tmp, capture_output=True,
                                         text=True, encoding="utf-8", errors="replace", timeout=30, stdin=subprocess.DEVNULL)
                    self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
                    self.assertEqual(list(Path(tmp).iterdir()), [], "--help must not write files")


if __name__ == "__main__":
    unittest.main()
