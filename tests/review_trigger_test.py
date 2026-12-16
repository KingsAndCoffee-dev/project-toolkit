"""REVIEW TRIGGER: a script decides when a second AI must look, and measures whether it pays off."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import git, make_repo, run, write  # noqa: E402


class ReviewTriggerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = make_repo(Path(self._tmp.name) / "p", {"a.py": "a\n", "AGENTS.md": "# r\n"})

    def check(self, *args: str):
        return run("review_trigger.py", "check", *args, cwd=self.repo)

    def test_risky_commands_need_review_and_safe_ones_skip(self) -> None:
        for command in ("rm -rf build", "git push origin main", "npm publish", "curl -X POST https://x.example", "gh pr merge 4"):
            with self.subTest(command):
                self.assertEqual(self.check("--command", command).returncode, 1)
        for command in ("ls -la", "python3 -m unittest", "git status"):
            with self.subTest(command):
                self.assertEqual(self.check("--command", command).returncode, 0)

    def test_diff_rules(self) -> None:
        write(self.repo, "a.py", "a\nb\n")
        self.assertEqual(self.check("--base", "HEAD").returncode, 0)
        write(self.repo, "AGENTS.md", "# changed\n")
        self.assertIn("security or rules file", self.check("--base", "HEAD").stdout)
        git(self.repo, "checkout", "-q", "--", "AGENTS.md")
        (self.repo / "a.py").unlink()
        self.assertIn("file deleted", self.check("--base", "HEAD").stdout)

    def test_big_diffs_need_review(self) -> None:
        write(self.repo, "big.py", "x\n" * 500)
        git(self.repo, "add", "-A")
        self.assertIn("big change", self.check("--base", "HEAD").stdout)

    def test_stats_recommend_dropping_a_reviewer_that_never_finds_anything(self) -> None:
        self.assertIn("No reviews", run("review_trigger.py", "stats", cwd=self.repo).stdout)
        for _ in range(20):
            run("review_trigger.py", "record", "--found", "no", cwd=self.repo)
        out = run("review_trigger.py", "stats", cwd=self.repo).stdout
        self.assertIn("0 of 20", out)
        self.assertIn("probably not worth", out)
        run("review_trigger.py", "record", "--found", "yes", "--note", "caught a delete", cwd=self.repo)
        rows = (self.repo / ".toolkit/review-log.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertTrue(json.loads(rows[-1])["found"])


if __name__ == "__main__":
    unittest.main()
