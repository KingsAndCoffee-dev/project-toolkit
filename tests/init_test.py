"""INIT: detects the project, writes gate.json, records the baseline only after confirmation, installs profiles."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import GIT, ROOT, git, make_repo, run, write  # noqa: E402


class InitTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name)

    def project(self, files: dict[str, str]) -> Path:
        repo = make_repo(self.base / "proj", files)
        shutil.copytree(ROOT, repo / "toolkit", ignore=shutil.ignore_patterns(".git", "__pycache__", "node_modules", ".toolkit"))
        return repo

    def steps(self, repo: Path) -> dict[str, list[str]]:
        return {s["name"]: s["run"] for s in json.loads((repo / "gate.json").read_text(encoding="utf-8"))["steps"]}

    def test_node_project_gets_tests_lint_ui_and_secret_steps(self) -> None:
        repo = self.project({"package.json": json.dumps({"scripts": {"test": "jest"}, "devDependencies": {"eslint": "9"}}),
                             "src/app.css": ".a{color:red}\n", "dist/index.html": "<p>x</p>\n"})
        done = run(str(repo / "toolkit/tools/init.py"), "--yes", cwd=repo)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        steps = self.steps(repo)
        self.assertEqual(steps["tests"], ["npm", "test"])
        self.assertEqual(steps["lint"], ["python3", "toolkit/tools/lint_ratchet.py"])
        self.assertEqual(steps["ui"][-1], "src")
        self.assertEqual(steps["secrets"][-1], "dist")
        self.assertIn("tree", steps)
        self.assertIn("instructions", steps)

    def test_python_project_uses_unittest_and_has_no_node_steps(self) -> None:
        repo = self.project({"tests/test_a.py": "import unittest\n"})
        run(str(repo / "toolkit/tools/init.py"), "--yes", cwd=repo)
        steps = self.steps(repo)
        self.assertEqual(steps["tests"][:3], ["python3", "-m", "unittest"])
        self.assertNotIn("lint", steps)
        self.assertNotIn("secrets", steps)

    def test_default_npm_placeholder_test_is_not_a_test(self) -> None:
        repo = self.project({"package.json": json.dumps({"scripts": {"test": 'echo "Error: no test specified" && exit 1'}})})
        run(str(repo / "toolkit/tools/init.py"), "--yes", cwd=repo)
        self.assertNotIn("tests", self.steps(repo))

    def test_baseline_needs_confirmation(self) -> None:
        repo = self.project({"AGENTS.md": "# Rules\n"})
        run(str(repo / "toolkit/tools/init.py"), cwd=repo)  # no --yes, no terminal
        self.assertFalse((repo / ".toolkit/instruction-hashes.json").exists())
        run(str(repo / "toolkit/tools/init.py"), "--yes", cwd=repo)
        self.assertTrue((repo / ".toolkit/instruction-hashes.json").exists())

    def test_existing_gate_is_kept_without_force(self) -> None:
        repo = self.project({"gate.json": '{"steps": []}\n'})
        run(str(repo / "toolkit/tools/init.py"), "--yes", cwd=repo)
        self.assertEqual(json.loads((repo / "gate.json").read_text(encoding="utf-8")), {"steps": []})

    def test_hooks_flag_installs_a_working_pre_commit(self) -> None:
        repo = self.project({"AGENTS.md": "# Rules\n"})
        run(str(repo / "toolkit/tools/init.py"), "--yes", "--hooks", cwd=repo)
        hook = repo / ".git/hooks/pre-commit"
        self.assertTrue(hook.exists())
        write(repo, "AGENTS.md", "# Rules\nedited without review\n")
        git(repo, "add", "-A")
        with self.assertRaises(RuntimeError):
            git(repo, "commit", "-qm", "sneaky")

    def test_profiles_copy_only_what_they_name(self) -> None:
        dest = self.base / "dest"
        run("init.py", "--install", str(dest), "--profile", "core", cwd=self.base)
        self.assertTrue((dest / "toolkit/tools/gate.py").exists())
        self.assertFalse((dest / "toolkit/tools/rules_court.py").exists())
        self.assertFalse((dest / "toolkit/site-kit").exists())
        run("init.py", "--install", str(dest), "--profile", "agents", cwd=self.base)
        self.assertTrue((dest / "toolkit/tools/house_blend.py").exists())
        self.assertTrue((dest / "toolkit/tools/network_allow.json").exists())

    def test_a_closed_input_that_claims_to_be_a_keyboard_does_not_crash_setup(self) -> None:
        # Windows reports NUL (a closed input) as a terminal, so input() raised EOFError and setup failed.
        import contextlib, io
        from unittest import mock
        repo = self.project({"AGENTS.md": "# Rules\n"})

        class FakeKeyboard(io.StringIO):
            def isatty(self) -> bool:
                return True

        sys.path.insert(0, str(repo / "toolkit/tools"))
        import init as init_tool
        class Out(io.StringIO):
            def reconfigure(self, **_: object) -> None:
                pass

        out = Out()
        with mock.patch.object(sys, "stdin", FakeKeyboard("")), contextlib.redirect_stdout(out):
            code = init_tool.main(["--root", str(repo)])
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("Baseline not recorded", out.getvalue())
        self.assertFalse((repo / ".toolkit/instruction-hashes.json").exists())  # no answer is never an approval

    def test_the_window_never_asks_init_a_question(self) -> None:
        repo = self.project({"AGENTS.md": "# Rules\n"})
        done = run(str(repo / "toolkit/tools/init.py"), "--no-prompt", cwd=repo)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertFalse((repo / ".toolkit/instruction-hashes.json").exists())


if __name__ == "__main__":
    unittest.main()
