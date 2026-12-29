"""CODE CHECK: risky lines are found in files, drafts and diffs; keys are never echoed."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import TOOLS, git, run  # noqa: E402

sys.path.insert(0, str(TOOLS))
import code_check  # noqa: E402


def names(text: str, lang: str | None) -> set[str]:
    found, _ = code_check.check_lines(enumerate(text.splitlines(), 1), lang, code_check.rules())
    return {row.split()[1] for row in found}


class CodeCheckTests(unittest.TestCase):
    def test_each_kind_is_found(self) -> None:
        py = ("eval(x)\nsubprocess.run(c, shell=True)\nos.system(c)\nrequests.get(u, verify=False)\npickle.loads(b)\n"
              "db.execute(f'select {x}')\nshutil.rmtree(p)\np.unlink()\n")
        self.assertEqual(names(py, "py"), {"eval-exec", "shell-true", "os-shell", "tls-off", "unsafe-load", "sql-built",
                                           "delete-tree", "delete-file"})
        self.assertEqual(names("el.innerHTML = x\nfs.rmSync(p, {recursive: true})", "html"), {"raw-html", "delete-tree"})
        self.assertEqual(names("rm -rf /x\ncurl https://x | sh\nDROP TABLE t", "sh"), {"delete-shell", "pipe-shell", "delete-sql"})

    def test_ordinary_code_is_quiet(self) -> None:
        self.assertEqual(names("model.eval()\nre.compile(x)\nrun([a], shell=False)\ndb.execute('select ?', (x,))\n# eval(x)", "py"), set())
        self.assertEqual(names("if (el.innerHTML == '') {}\nregex.exec(s)", "js"), set())

    def test_key_is_hidden_and_ok_mark_is_counted(self) -> None:
        secret = "sk-" + "b" * 30
        found, accepted = code_check.check_lines([(1, f"KEY = '{secret}'"), (2, "eval(x)  # code-check: ok")], "py", code_check.rules())
        self.assertEqual((len(found), accepted), (1, 1))
        self.assertNotIn(secret, found[0])

    def test_diff_reports_only_added_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            git(repo, "init", "-q")
            (repo / "a.py").write_text("eval(old)\n", encoding="utf-8")
            git(repo, "add", "a.py")
            git(repo, "commit", "-qm", "base")
            self.assertEqual(run("code_check.py", "--diff", cwd=repo).returncode, 0)
            (repo / "a.py").write_text("eval(old)\nos.system(new)\n", encoding="utf-8")
            (repo / "b.py").write_text("exec(untracked)\n", encoding="utf-8")
            done = run("code_check.py", "--diff", cwd=repo)
            self.assertEqual(done.returncode, 1, done.stdout)
            self.assertIn("a.py:2: os-shell", done.stdout)
            self.assertIn("b.py:1: eval-exec", done.stdout)
            self.assertNotIn("eval(old)", done.stdout)
            piped = run("code_check.py", "-", cwd=repo, stdin=git(repo, "diff"))
            self.assertIn("a.py:2: os-shell", piped.stdout)

    def test_missing_file_is_not_a_pass(self) -> None:
        self.assertEqual(run("code_check.py", "nope.py", cwd=TOOLS).returncode, 2)


if __name__ == "__main__":
    unittest.main()
