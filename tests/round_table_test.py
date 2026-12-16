"""ROUND TABLE: PUSH or HOLD, and a branch must not be able to loosen the rules that judge it."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import git, make_repo, run, write  # noqa: E402

RULES = "# Round table\n- max-files: 2\n- max-lines: 50\n- hold: `docs/*`\n"


class RoundTableTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = make_repo(Path(self._tmp.name) / "p", {"README.md": "hi\n", "ROUND-TABLE.md": RULES, "src/a.py": "a\n"})
        git(self.repo, "checkout", "-q", "-b", "feature")

    def verdict(self) -> tuple[int, str]:
        done = run("round_table.py", "main", cwd=self.repo)
        return done.returncode, done.stdout

    def test_small_change_may_push(self) -> None:
        write(self.repo, "src/a.py", "a\nb\n")
        self.assertEqual(self.verdict()[0], 0)

    def test_instruction_files_always_hold(self) -> None:
        write(self.repo, "AGENTS.md", "# new\n")
        code, out = self.verdict()
        self.assertEqual(code, 1)
        self.assertIn("protected file: AGENTS.md", out)

    def test_rule_file_hold_patterns_apply(self) -> None:
        write(self.repo, "docs/x.md", "x\n")
        self.assertEqual(self.verdict()[0], 1)

    def test_too_many_files_hold(self) -> None:
        for name in ("a1", "a2", "a3"):
            write(self.repo, f"src/{name}.py", "x\n")
        code, out = self.verdict()
        self.assertEqual(code, 1)
        self.assertIn("too big", out)

    def test_branch_cannot_loosen_its_own_rules(self) -> None:
        write(self.repo, "ROUND-TABLE.md", "# Round table\n- max-files: 99\n- max-lines: 9999\n")
        for name in ("a1", "a2", "a3"):
            write(self.repo, f"src/{name}.py", "x\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "loosen")
        code, out = self.verdict()
        self.assertEqual(code, 1, out)
        self.assertIn("protected file: ROUND-TABLE.md", out)

    def test_deleted_and_binary_files_hold(self) -> None:
        (self.repo / "src" / "a.py").unlink()
        (self.repo / "blob.bin").write_bytes(b"\0\1\2")
        code, out = self.verdict()
        self.assertEqual(code, 1)
        self.assertIn("file deleted", out)
        self.assertIn("binary file", out)


if __name__ == "__main__":
    unittest.main()
