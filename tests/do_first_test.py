"""The prompt hook does the clear checks itself: each kind of ask, the time limit, secret files and the off switch."""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import do_first
from support import make_repo


class Base(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "project"
        self.root.mkdir()
        make_repo(self.root)
        env = mock.patch.dict(os.environ, {"DSM_HOME": str(Path(tmp.name) / "dsm")})
        env.start()
        self.addCleanup(env.stop)
        self.drafts, self.searches = [], []

    def run_hook(self, prompt, **kw):
        kw.setdefault("draft", lambda text, left: self.drafts.append(text) or "A short summary.")
        kw.setdefault("research", lambda topic: self.searches.append(topic) or 41)
        return do_first.run(prompt, str(self.root), **kw)


class Checks(Base):
    def test_git_status_is_run(self):
        (self.root / "new-file.txt").write_text("x", encoding="utf-8")
        out = self.run_hook("check git status")
        self.assertIn("Already done", out["note"])
        self.assertIn("new-file.txt", out["note"])
        self.assertEqual(out["done"], ["check git status"])

    def test_list_and_find_files(self):
        (self.root / "alpha.md").write_text("x", encoding="utf-8")
        self.assertIn("alpha.md", self.run_hook("list files")["note"])
        self.assertIn("alpha.md", self.run_hook("find files named alpha.md")["note"])

    def test_disk_space(self):
        self.assertIn("disk_free", self.run_hook("how much disk space is free?")["note"])

    def test_folder_outside_the_project_is_left_alone(self):
        self.assertEqual(self.run_hook("list files in ../")["note"], "")

    def test_design_and_coding_get_nothing(self):
        for prompt in ("fix the git status parser", "design a new login screen", "why does the build fail?",
                       "add a button that lists files", "thanks, that looks good"):
            self.assertEqual(self.run_hook(prompt)["note"], "", prompt)

    def test_notifications_are_not_prompts(self):
        self.assertEqual(self.run_hook("<task-notification>git status</task-notification>")["note"], "")

    def test_long_output_is_cut(self):
        for n in range(90):
            (self.root / f"f{n:02}.txt").write_text("x", encoding="utf-8")
        note = self.run_hook("list files")["note"]
        self.assertLessEqual(len(note.splitlines()), 45)
        self.assertIn("cut", note)


class RunTests(Base):
    def add_test(self, body):
        (self.root / "tests").mkdir()
        (self.root / "tests" / "a_test.py").write_text("", encoding="utf-8")
        (self.root / "tests" / "test_a.py").write_text(
            f"import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        {body}\n", encoding="utf-8")

    def test_only_in_a_toolkit_folder(self):
        self.add_test("pass")
        self.assertEqual(self.run_hook("run the tests")["note"], "")
        (self.root / ".toolkit").mkdir()
        self.assertIn("PASS", self.run_hook("run the tests")["note"])

    def test_failure_is_reported(self):
        self.add_test("self.fail('boom')")
        (self.root / ".toolkit").mkdir()
        note = self.run_hook("run the tests")["note"]
        self.assertIn("FAIL", note)
        self.assertIn("boom", note)

    def test_files_named_like_this_project_are_found(self):
        self.add_test("pass")
        (self.root / "tests" / "test_a.py").rename(self.root / "tests" / "a_test.py.tmp")
        (self.root / "tests" / "a_test.py.tmp").replace(self.root / "tests" / "a_test.py")
        (self.root / ".toolkit").mkdir()
        self.assertIn("Ran 1 test", self.run_hook("run the tests")["note"])

    def test_slow_run_is_dropped_and_named(self):
        self.add_test("import time; time.sleep(30)")
        (self.root / ".toolkit").mkdir()
        start = time.time()
        out = self.run_hook("run the tests", limit=2)
        self.assertLess(time.time() - start, 8)
        self.assertIn("Not finished", out["note"])
        self.assertIn("run the tests", out["note"])
        self.assertEqual(out["done"], [])


class Drafts(Base):
    def test_named_file_is_drafted_and_marked_unchecked(self):
        (self.root / "notes.md").write_text("The launch moved to Friday.", encoding="utf-8")
        note = self.run_hook("summarize notes.md")["note"]
        self.assertIn("unchecked", note)
        self.assertIn("A short summary.", note)
        self.assertIn("The launch moved to Friday.", self.drafts[0])

    def test_no_material_no_draft(self):
        self.assertEqual(self.run_hook("write a commit message")["note"], "")
        self.assertEqual(self.drafts, [])

    def test_secret_files_are_never_read(self):
        (self.root / ".env").write_text("KEY=hunter2", encoding="utf-8")
        self.assertEqual(self.run_hook("summarize .env")["note"], "")
        self.assertEqual(self.drafts, [])

    def test_file_outside_the_project_is_never_read(self):
        (self.root.parent / "other.md").write_text("private", encoding="utf-8")
        self.assertEqual(self.run_hook("summarize ../other.md")["note"], "")
        self.assertEqual(self.drafts, [])

    def test_no_loaded_model_no_draft(self):
        (self.root / "notes.md").write_text("Hello.", encoding="utf-8")
        self.assertEqual(self.run_hook("summarize notes.md", draft=lambda text, left: None)["done"], [])


class Research(Base):
    def test_one_job_is_queued(self):
        out = self.run_hook("research free text to speech engines. Then research free game fonts online.")
        self.assertEqual(len(self.searches), 1)
        self.assertIn("job 41", out["note"])
        self.assertIn("approv", out["note"])

    def test_keys_are_masked(self):
        self.run_hook("research why token=abcdefgh12345678 is rejected")
        self.assertNotIn("abcdefgh12345678", " ".join(self.searches))


class Switch(Base):
    def test_off_switch(self):
        (self.root / ".toolkit").mkdir()
        (self.root / ".toolkit" / "lookup.json").write_text(json.dumps({"do_first": False}), encoding="utf-8")
        self.assertEqual(self.run_hook("check git status"), {"note": "", "done": []})

    def test_each_run_is_recorded(self):
        self.run_hook("check git status")
        rows = list((Path(os.environ["DSM_HOME"]) / "activity").glob("*.json"))
        self.assertEqual(json.loads(rows[0].read_text(encoding="utf-8"))["state"], "done")


if __name__ == "__main__":
    unittest.main()
