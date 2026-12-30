"""A "team edit" job: any chat may ask, the person approves, then Codex or Antigravity (fakes here) edits the files."""
from __future__ import annotations

import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsm import caps, procs, router, team, working  # noqa: E402
from test_lead import Fake  # noqa: E402


class TeamEditTests(Fake):
    def setUp(self) -> None:
        super().setUp()
        self.folder = self.root / "shop"
        self.folder.mkdir()
        (self.folder / "old.txt").write_text("x", encoding="utf-8")
        home = mock.patch.object(caps, "_home", lambda: self.home)
        home.start()
        self.addCleanup(home.stop)

    def args(self, job="EDITFILE the menu", program="codex", files="a.js"):
        return {"path": "shop", "program": program, "files": files, "job": job}

    def test_a_chat_can_ask_and_it_waits_for_the_person(self):
        cap, args, why = router.route('edit codex: "shop" files=a.js,b.js add the menu')
        self.assertEqual((cap, args), ("team.edit", {"path": "shop", "program": "codex", "files": "a.js,b.js", "job": "add the menu"}))
        self.assertIn("approval", why)
        jid = self.store.submit(cap, args)
        self.assertEqual(self.store.get(jid)["state"], "needs-approval")
        self.assertTrue(caps.CAPS[cap]["approval"] and caps.CAPS[cap]["once"] and caps.CAPS[cap]["slot"] == "paid")
        row = working.jobs([self.store.get(jid)], [], time.time())[0]
        self.assertEqual((row["project"], row["state"]), ("shop", "ask"))
        for part in ("add the menu", "a.js,b.js"):
            self.assertIn(part, row["job"])

    def test_bad_requests_are_refused(self):
        for more in ({"program": "claude"}, {"files": "../x"}, {"files": ""}, {"job": "a | b"}):
            self.assertTrue(caps.check_args("team.edit", {**self.args(), **more}), more)

    def test_it_edits_claims_the_files_and_reports_what_changed(self):
        out = caps.run("team.edit", self.args(), self.root)
        self.assertTrue(out["ok"], out)
        self.assertIn("Changed files: a.js", out["output"])
        line = " ".join(self.runs()[-1]["argv"])
        self.assertIn("--sandbox workspace-write", line)
        self.assertIn("network_access=false", line)
        for bad in ("dangerously", "bypass"):
            self.assertNotIn(bad, line)
        self.assertIn("| codex | a.js | review |", (self.folder / "TEAM.md").read_text(encoding="utf-8"))
        again = caps.run("team.edit", self.args("something else"), self.root)
        self.assertFalse(again["ok"])
        self.assertIn("conflicts", again["error"])
        out = caps.run("team.edit", self.args("EDITFILE more", "antigravity", "b.js"), self.root)
        self.assertTrue(out["ok"], out)
        self.assertIn("accept-edits", self.runs()[-1]["argv"])
        self.assertIn("--sandbox", self.runs()[-1]["argv"])

    def test_a_change_outside_its_files_is_pointed_out(self):
        out = caps.run("team.edit", self.args(files="other.js"), self.root)
        self.assertIn("NOT in its list: a.js", out["output"])

    def test_stop_ends_it_and_frees_the_files(self):
        stopper, seen = procs.Stopper(), []

        def work():
            try:
                with procs.using(stopper):
                    caps.run("team.edit", self.args("HANGHELP"), self.root)
            except procs.Stopped:
                seen.append("stopped")

        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        end = time.time() + 20
        while not self.runs() and time.time() < end:
            time.sleep(0.05)
        stopper.stop()
        thread.join(20)
        self.assertEqual(seen, ["stopped"])
        self.assertIn("| failed |", (self.folder / "TEAM.md").read_text(encoding="utf-8"))
        self.assertEqual(team.add(self.folder, "another", "codex", ["a.js"]), "2")


if __name__ == "__main__":
    unittest.main()
