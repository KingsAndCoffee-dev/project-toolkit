"""SAFE PUSH: gate first, typed yes only, never a force-push."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import TOOLS, git, make_repo, run, write

try:
    import pty
except ImportError:  # Windows
    pty = None


class SafePushTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = Path(self._tmp.name)
        self.remote = base / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)], check=True)
        self.repo = make_repo(base / "work")
        git(self.repo, "remote", "add", "origin", str(self.remote))
        git(self.repo, "push", "-q", "origin", "main")
        write(self.repo, "new.txt", "x\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "new work")

    def remote_head(self) -> str:
        return subprocess.run(["git", "--git-dir", str(self.remote), "rev-parse", "main"], capture_output=True, text=True).stdout.strip()

    def test_failing_gate_blocks_the_push(self) -> None:
        write(self.repo, "gate.json", json.dumps({"steps": [{"name": "bad", "run": [sys.executable, "-c", "raise SystemExit(1)"]}]}))
        before = self.remote_head()
        done = run("safe_push.py", cwd=self.repo)
        self.assertEqual(done.returncode, 1)
        self.assertEqual(self.remote_head(), before)

    def test_no_terminal_means_no_push(self) -> None:
        before = self.remote_head()
        done = run("safe_push.py", "--skip-gate", cwd=self.repo, stdin="yes\n")
        self.assertEqual(done.returncode, 1)
        self.assertEqual(self.remote_head(), before)

    def test_closed_stdin_means_no_push(self) -> None:
        before = self.remote_head()
        done = subprocess.run(
            [sys.executable, str(TOOLS / "safe_push.py"), "--skip-gate"],
            cwd=self.repo,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("interactive confirmation", done.stderr)
        self.assertEqual(self.remote_head(), before)

    @unittest.skipIf(pty is None, "needs a pseudo-terminal")
    def test_typed_yes_pushes_and_anything_else_does_not(self) -> None:
        for answer, pushed in (("no\n", False), ("yes\n", True)):
            before = self.remote_head()
            master, slave = pty.openpty()
            proc = subprocess.Popen([sys.executable, str(TOOLS / "safe_push.py"), "--skip-gate"], cwd=self.repo,
                                    stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            os.write(master, answer.encode())
            proc.communicate(timeout=30)
            os.close(master), os.close(slave)
            self.assertEqual(self.remote_head() != before, pushed, answer)

    def test_source_never_builds_a_force_push(self) -> None:
        source = (TOOLS / "safe_push.py").read_text(encoding="utf-8")
        pushes = re.findall(r"\[[^\]]*['\"]push['\"][^\]]*\]", source)
        self.assertTrue(pushes)
        for call in pushes:
            self.assertNotRegex(call, r"force|['\"]-f['\"]|\+")


if __name__ == "__main__":
    unittest.main()
