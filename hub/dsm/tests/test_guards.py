"""Who gets the session token, what an approval covers, and the shape asked of the local model."""
import http.client
import io
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsm import caps, controller, local  # noqa: E402
from dsm.store import Store, content_hash, filled  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        patch = mock.patch.object(controller, "HOME", self.home)
        patch.start()
        self.addCleanup(patch.stop)
        self.control = controller.Controller()
        self.store = self.control.store
        self.addCleanup(self.store.close)


class PageTests(Base):
    def setUp(self):
        super().setUp()
        self.server = controller.Server(("127.0.0.1", 0), controller.make_handler(self.control))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.host = f"127.0.0.1:{controller.PORT}"

    def call(self, method, path, headers=None, body=None):
        link = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=10)
        self.addCleanup(link.close)
        link.request(method, path, json.dumps(body) if body is not None else None, {"Host": self.host, **(headers or {})})
        reply = link.getresponse()
        return reply.status, json.loads(reply.read())

    def test_only_the_dashboard_page_gets_the_token(self):
        page = {"Sec-Fetch-Site": "same-origin"}
        self.assertEqual(self.call("GET", "/api/session", page), (200, {"token": self.control.token}))
        named = f"localhost:{controller.PORT}"
        self.assertEqual(self.call("GET", "/api/session", {**page, "Host": named})[0], 200)
        for wrong in ({}, {"Sec-Fetch-Site": "same-site"}, {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "none"},
                      {**page, "Host": "pc.tail1234.ts.net"}, {**page, "Origin": "http://evil.example"},
                      {**page, "Origin": "http://localhost:3000"}, {**page, "Origin": f"https://{self.host}"},
                      {**page, "Tailscale-User-Login": "a@b.c"}, {**page, "X-Forwarded-For": "100.64.0.2"}):
            status, body = self.call("GET", "/api/session", wrong)
            self.assertEqual(status, 403, wrong)
            self.assertNotIn("token", body)

    def test_another_computer_is_refused_even_with_the_right_headers(self):
        handler = self.server.RequestHandlerClass
        request = handler.__new__(handler)
        request.headers = {"Host": self.host}
        for peer, allowed in (("127.0.0.1", True), ("192.168.1.9", False)):
            request.client_address = (peer, 5)
            self.assertEqual(request._local(), allowed)

    def test_the_page_must_send_back_what_it_showed(self):
        jid = self.store.submit("llm.codex", {"prompt": "as shown"})
        auth = {"X-DSM-Token": self.control.token, "Origin": f"http://{self.host}"}
        shown = next(j for j in self.call("GET", "/api/state")[1]["jobs"] if j["id"] == jid)["shown"]
        self.assertEqual(self.call("POST", "/api/approve", auth, {"id": jid})[0], 400)
        self.assertEqual(self.call("POST", "/api/approve", auth, {"id": jid, "shown": "0" * 64})[0], 400)
        self.assertEqual(self.store.get(jid)["state"], "needs-approval")
        self.assertEqual(self.call("POST", "/api/approve", auth, {"id": jid, "shown": shown}), (200, {"ok": True}))
        self.assertEqual(self.store.get(jid)["approved_hash"], shown)


class ApprovalTests(Base):
    def work(self, jid):
        job = self.store.claim("main-pc", ["llm.codex"])
        self.assertEqual(job["id"], jid)
        self.control.busy["main-pc"]["paid"] += 1
        with mock.patch.object(caps, "run", return_value=caps._done(True, "answer")) as ran:
            self.control._work("main-pc", job)
        return ran

    def test_unchanged_runs_and_changed_or_unapproved_does_not(self):
        for change, runs in (("", 1), ("UPDATE jobs SET args='{\"prompt\": \"other\"}' WHERE id=?", 0),
                             ("UPDATE jobs SET approved_hash=NULL WHERE id=?", 0)):
            jid = self.store.submit("llm.codex", {"prompt": "do it"}, reuse=False)
            self.assertTrue(self.store.approve(jid))
            self.assertFalse(self.store.approve(jid))
            if change:
                self.store.db.execute(change, (jid,))
            self.assertEqual(self.work(jid).call_count, runs, change)
            job = self.store.get(jid)
            self.assertEqual(job["state"], "done" if runs else "failed")
            self.assertEqual("not the content that was approved" in job["error"], not runs)

    def test_an_earlier_result_edited_after_the_yes_stops_the_job(self):
        result = self.home / "stages" / "one" / "output" / "result.md"
        result.parent.mkdir(parents=True)
        for edit in (False, True):
            result.write_text("first", encoding="utf-8")
            jid = self.store.submit("llm.codex", {"prompt": "use {out:one}"}, reuse=False,
                                    meta={"project": str(self.home), "stage": {"id": "two"}})
            self.assertEqual(filled(self.store.get(jid)), {"prompt": "use first"})
            self.store.approve(jid)
            if edit:
                result.write_text("swapped", encoding="utf-8")
            self.assertEqual(self.work(jid).call_count, 0 if edit else 1)

    def test_an_old_queue_gains_the_column(self):
        path = self.home / "old.db"
        old = Store(path, caps.CAPS)
        old.db.execute("ALTER TABLE jobs DROP COLUMN approved_hash")
        old.close()
        store = Store(path, caps.CAPS)
        self.addCleanup(store.close)
        jid = store.submit("llm.codex", {"prompt": "x"})
        store.approve(jid)
        job = store.get(jid)
        self.assertEqual(job["approved_hash"], content_hash(job, job["args"]))


class ShapeTests(unittest.TestCase):
    def test_the_sorter_asks_ollama_for_a_fixed_shape(self):
        reply = io.BytesIO(json.dumps({"message": {"content": '{"kind": "general"}'}}).encode())
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(local, "_server", return_value="http://x"), \
                mock.patch("urllib.request.OpenerDirector.open", return_value=reply) as sent:
            self.assertEqual(local.sort_job(Path(tmp), "plan it"), "general")
        self.assertEqual(json.loads(sent.call_args[0][0].data)["format"], local.SHAPE)


if __name__ == "__main__":
    unittest.main()
