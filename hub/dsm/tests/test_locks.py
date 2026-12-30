"""Approvals are signed with a key no other program has, so an edited queue or the command line cannot spend."""
from __future__ import annotations

import http.client
import io
import json
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2] / "icm-actuator")]

import run  # noqa: E402
import worker  # noqa: E402
from dsm import autoapprove, caps, controller, deep, lead  # noqa: E402
from dsm.store import Store, content_hash  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        patch = mock.patch.object(controller, "HOME", self.home)
        patch.start()
        self.addCleanup(patch.stop)
        self.control = controller.Controller()
        self.store = self.control.store
        self.addCleanup(self.store.close)

    def outsider(self):
        """Another program opening the same queue file."""
        store = Store(self.home / "queue.db", caps.CAPS)
        self.addCleanup(store.close)
        return store

    def work(self, jid):
        job = self.store.claim("main-pc", ["llm.codex"])
        if not job:
            return None
        self.assertEqual(job["id"], jid)
        self.control.busy["main-pc"]["paid"] += 1
        with mock.patch.object(caps, "run", return_value=caps._done(True, "answer")) as ran:
            self.control._work("main-pc", job)
        return ran.call_count


class SignedTests(Base):
    def test_an_approval_from_the_page_runs_once(self):
        jid = self.store.submit("llm.codex", {"prompt": "do it"})
        self.assertTrue(self.store.approve(jid))
        self.assertEqual(self.work(jid), 1)
        self.store.db.execute("UPDATE jobs SET state='ready', attempts=0 WHERE id=?", (jid,))
        self.assertEqual(self.work(jid), 0, "the same yes cannot be replayed")

    def test_another_program_or_an_edited_queue_cannot_make_a_paid_job_run(self):
        def forged_by_edit(jid):
            job = self.store.get(jid)
            self.store.db.execute("UPDATE jobs SET state='ready', approved=1, approved_hash=?, signature='x' WHERE id=?",
                                  (content_hash(job, job["args"]), jid))

        def approved_elsewhere(jid):
            self.assertTrue(self.outsider().approve(jid))

        def changed_after(jid):
            self.store.approve(jid)
            self.store.db.execute("UPDATE jobs SET args='{\"prompt\": \"other\"}' WHERE id=?", (jid,))

        def moved_to_another_job(jid):
            first = self.store.submit("llm.codex", {"prompt": "x"}, reuse=False)
            self.store.approve(first)
            row = self.store.get(first)
            self.store.cancel(first)
            self.store.db.execute("UPDATE jobs SET state='ready', approved_hash=?, signature=? WHERE id=?",
                                  (row["approved_hash"], row["signature"], jid))

        for how in (forged_by_edit, approved_elsewhere, changed_after, moved_to_another_job):
            jid = self.store.submit("llm.codex", {"prompt": "do it"}, reuse=False)
            how(jid)
            self.assertEqual(self.work(jid), 0, how.__name__)
            job = self.store.get(jid)
            self.assertEqual((job["state"], job["approved"]), ("needs-approval", 0), how.__name__)
            self.assertIn("Approve it on the dashboard", job["error"])
            self.assertEqual(self.control.busy["main-pc"]["paid"], 0)
            self.store.cancel(jid)

    def test_the_command_line_and_the_worker_cannot_approve_or_run_paid_work(self):
        jid = self.store.submit("llm.codex", {"prompt": "do it"})
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(run.main(["approve", str(jid)]), 1)
        self.assertIn("dashboard", out.getvalue())
        self.assertEqual(self.store.get(jid)["state"], "needs-approval")
        out = io.StringIO()
        sent = io.TextIOWrapper(io.BytesIO(json.dumps({"cap": "llm.codex", "args": {"prompt": "x"}}).encode()))
        with redirect_stdout(out), mock.patch.object(sys, "stdin", sent), mock.patch.object(caps, "run") as ran:
            worker.main()
        self.assertEqual(ran.call_count, 0)
        self.assertFalse(json.loads(out.getvalue().strip())["ok"])


class AutoTests(Base):
    def test_only_jobs_the_research_loop_wrote_in_this_process_are_signed(self):
        root = self.home / "root"
        root.mkdir()
        autoapprove.turn(self.home, True)
        with mock.patch.object(deep, "installed", lambda: ("llm.codex",)):
            deep.research("game menu layout", root, store=self.store, search=lambda r, q: "Status: pass\n")
        mine = [j["id"] for j in self.store.recent(10) if j["cap"] == "llm.codex"]
        forged = self.store.submit("llm.codex", {"prompt": "spend it"}, meta={"auto": "research"})
        autoapprove.tick(self.store, self.home)
        self.assertEqual(self.store.get(mine[0])["state"], "ready")
        self.assertEqual(self.store.get(forged)["state"], "needs-approval")
        self.assertEqual(self.work(mine[0]), 1)

    def test_the_switch_cannot_be_turned_on_by_writing_a_file(self):
        (self.home / "auto-research.json").write_text('{"until": 9999999999, "left": 60}', encoding="utf-8")
        self.assertFalse(autoapprove.status(self.home)["on"])


class RouteTests(Base):
    def setUp(self):
        super().setUp()
        self.server = controller.Server(("127.0.0.1", 0), controller.make_handler(self.control))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.host = f"127.0.0.1:{controller.PORT}"

    def post(self, path, body, own=True, method="POST"):
        link = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=20)
        self.addCleanup(link.close)
        headers = {"Host": self.host, "X-DSM-Token": self.control.token}
        if own:
            headers["Sec-Fetch-Site"] = "same-origin"
        link.request(method, path, None if body is None else json.dumps(body), headers)
        reply = link.getresponse()
        return reply.status, json.loads(reply.read())

    def test_the_persons_yes_on_the_page_runs_the_job_with_no_extra_step(self):
        jid = self.store.submit("llm.codex", {"prompt": "as shown"})
        shown = next(j for j in self.post("/api/state", None, method="GET")[1]["jobs"] if j["id"] == jid)["shown"]
        self.assertEqual(self.post("/api/approve", {"id": jid, "shown": shown}), (200, {"ok": True}))
        self.assertEqual(self.work(jid), 1)


class LeadTests(unittest.TestCase):
    def test_claude_is_refused_dsms_own_folder_before_and_after_go(self):
        home = Path(tempfile.gettempdir()) / "somewhere" / "dsm-home"
        for go in (False, True):
            line = lead.command("claude", "x.exe", go, "", home=home)
            denied = line[line.index("--disallowedTools") + 1:]
            for tool in ("Read", "Edit", "Write"):
                self.assertIn(f"{tool}(~/.dsm-orchestrator/**)", denied)
                self.assertTrue(any(d.startswith(f"{tool}(//") and d.endswith("dsm-home/**)") for d in denied), (tool, denied))

    def test_every_lead_is_told_never_to_approve(self):
        record = {"name": "n", "idea": "i", "answers": {}, "existing": False, "go": False, "lead": "codex"}
        for go in (False, True):
            said = lead._brief({**record, "go": go}, Path("."))
            for part in ("Never approve", "run.py approve", "queue"):
                self.assertIn(part, said)


if __name__ == "__main__":
    unittest.main()
