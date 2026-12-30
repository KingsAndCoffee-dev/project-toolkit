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


class ScreenTests(unittest.TestCase):
    """The Agents screen: DSM runs Orca hidden and shows its terminals itself."""

    def setUp(self) -> None:
        self.sent = []
        self.up = True
        patch = mock.patch.object(orca, "find_orca", lambda: "orca.exe")
        patch.start()
        self.addCleanup(patch.stop)

    def fake(self, *args, timeout=0):
        self.sent.append(args)
        if args[0] == "status":
            return {"runtime": {"reachable": self.up}}
        if args[:2] == ("worktree", "ps"):
            return {"worktrees": [{"repo": "app", "displayName": "main", "branch": "refs/heads/main", "path": "C:/w/app"}]}
        if args[:2] == ("terminal", "list"):
            closed = {a[3] for a in self.sent if a[:2] == ("terminal", "close")}
            return {"terminals": [t for t in ({"handle": "term_a1", "title": "claude", "worktreePath": "C:\\w\\app", "connected": True},
                                              {"handle": "term_b2", "title": "old", "worktreePath": "C:/w/app", "connected": False})
                                  if t["handle"] not in closed]}
        if args[:2] == ("terminal", "read"):
            return {"terminal": {"status": "running", "tail": ["one", "two"]}}
        return {}

    def test_one_press_opens_one_window(self):
        lists = [["term_old"], ["term_old", "term_aa", "term_bb"]]

        closed = []

        def fake(*args, timeout=0):
            if args[:2] == ("terminal", "close"):
                closed.append(args[3])
            if args[:2] == ("terminal", "list"):
                return {"terminals": [{"handle": h, "worktreePath": "C:/w/app"} for h in lists.pop(0)]}
            if args[:2] == ("terminal", "create"):
                return {"terminal": {"handle": "term_aa"}}
            return self.fake(*args)

        with mock.patch.object(orca, "call", fake), mock.patch.object(orca.time, "sleep", lambda s: None):
            made = orca.act({"do": "new", "path": "C:/w/app"})
        self.assertEqual(made, {"handle": "term_aa"})
        self.assertEqual(closed, ["term_bb"])

    def test_menu_keys_go_through_without_an_added_enter(self):
        with mock.patch.object(orca, "call", self.fake):
            for press in ("down", "enter"):
                orca.act({"do": "key", "handle": "term_ab12", "key": press})
            with self.assertRaises(ValueError):
                orca.act({"do": "key", "handle": "term_ab12", "key": "rm -rf"})
        self.assertEqual(self.sent, [("terminal", "send", "--terminal", "term_ab12", "--text", "\x1b[B"),
                                     ("terminal", "send", "--terminal", "term_ab12", "--text", "\r")])

    def test_it_never_opens_orcas_window_and_starts_the_hidden_server(self):
        self.up = False
        started = []
        def spawn():
            started.append(1)
            self.up = True
        with mock.patch.object(orca, "call", self.fake), mock.patch.object(orca, "spawn_server", spawn):
            shown = orca.view()
        self.assertEqual((started, shown["running"]), ([1], True))
        self.assertNotIn("open", [a[0] for a in self.sent])

    def test_each_workspace_lists_its_live_terminals_first(self):
        with mock.patch.object(orca, "call", self.fake):
            row = orca.view()["rows"][0]
        self.assertEqual([(x["handle"], x["live"]) for x in row["terminals"]], [("term_a1", True), ("term_b2", False)])

    def test_read_send_close_and_new(self):
        with mock.patch.object(orca, "call", self.fake):
            self.assertEqual(orca.act({"do": "read", "handle": "term_a1"})["lines"], ["one", "two"])
            orca.act({"do": "send", "handle": "term_a1", "text": "hello & del x"})
            orca.act({"do": "close", "handle": "term_a1"})
            orca.act({"do": "new", "path": "C:/w/app"})
        self.assertIn(("terminal", "send", "--terminal", "term_a1", "--text", "hello & del x", "--enter"), self.sent)
        self.assertIn(("terminal", "close", "--terminal", "term_a1", "--tab"), self.sent)
        self.assertIn(("terminal", "create", "--worktree", "path:C:/w/app"), self.sent)

    def test_bad_requests_never_reach_orca(self):
        with mock.patch.object(orca, "call", self.fake):
            for body in ({"do": "read", "handle": "--all"}, {"do": "send", "handle": "term_a1", "text": ""},
                         {"do": "send", "handle": "term_a1", "text": "x" * 5000}, {"do": "new", "path": "C:/elsewhere"},
                         {"do": "rm"}):
                with self.assertRaises(ValueError, msg=body):
                    orca.act(body)
        self.assertFalse([a for a in self.sent if a[:2] in (("terminal", "send"), ("terminal", "create"))])


if __name__ == "__main__":
    unittest.main()
