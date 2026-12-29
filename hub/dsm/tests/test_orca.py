"""Orca bridge: a job reaches Orca only as an approved, one-time, workspace-bound hand-off."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsm import caps, orca, router  # noqa: E402


class OrcaTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "app" / ".git").mkdir(parents=True)
        (self.root / "plain").mkdir()
        self.sent = []

    def fake(self, *args, timeout=0):
        self.sent.append(args)
        if args[0] == "status":
            return {"runtime": {"reachable": True}}
        return {"repos": []} if args[:2] == ("repo", "list") else {}

    def job(self, **over):
        args = {"path": "app", "agent": "claude", "prompt": "Fix the login page"} | over
        with mock.patch.object(orca, "call", self.fake):
            return caps.run("orca.agent", args, self.root)

    def test_it_needs_the_person_and_runs_once(self):
        spec = caps.CAPS["orca.agent"]
        self.assertTrue(spec["approval"])
        self.assertEqual((spec["effect"], spec["slot"], spec["cache"]), ("external", "paid", False))

    def test_adds_the_project_and_starts_in_a_new_worktree(self):
        done = self.job()
        self.assertTrue(done["ok"], done)
        self.assertIn(("repo", "add", "--path", str(self.root / "app")), self.sent)
        made = self.sent[-1]
        self.assertEqual(made[:2], ("worktree", "create"))
        self.assertEqual(made[made.index("--prompt") + 1], "Fix the login page")

    def test_refuses_outside_the_workspace_non_git_and_unknown_agents(self):
        for over in ({"path": ".."}, {"path": "plain"}, {"agent": "bash"}, {"prompt": " "}):
            self.assertFalse(self.job(**over)["ok"], over)
        self.assertNotIn("worktree", [a[0] for a in self.sent])

    def test_the_words_orca_folder_task_route_here(self):
        cap, args, _ = router.route("orca: app fix the login page")
        self.assertEqual((cap, args), ("orca.agent", {"path": "app", "agent": "claude", "prompt": "fix the login page"}))
        self.assertEqual(router.route('orca codex: "my app" add tests')[1], {"path": "my app", "agent": "codex", "prompt": "add tests"})


if __name__ == "__main__":
    unittest.main()
