"""A yes covers one run: cancel and pause take it back, and a new yes works again. The queue never locks itself."""
from __future__ import annotations

import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsm import caps  # noqa: E402
from dsm.store import Signer, Store, content_hash, filled  # noqa: E402


class QueueSafetyTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(Path(temp.name) / "q.db", caps.CAPS, Signer())
        self.addCleanup(self.store.close)

    def approved(self, cap="llm.claude", **more):
        jid = self.store.submit(cap, {"prompt": "x"}, **more)
        self.assertTrue(self.store.approve(jid))
        return jid

    def may_run(self, jid):
        job = self.store.get(jid)
        return self.store.signer.take(job, content_hash(job, filled(job)))

    def signature(self, jid):
        return self.store.db.execute("SELECT approved, approved_hash, signature FROM jobs WHERE id=?", (jid,)).fetchone()

    def forge_back(self, jid, saved):
        """Another program puts a copied signature back into the file."""
        self.store.db.execute("UPDATE jobs SET state='ready', approved=?, approved_hash=?, signature=? WHERE id=?", (*saved, jid))

    def test_cancel_and_pause_take_the_yes_back_even_from_a_copy(self):
        for end in (self.store.cancel, self.store.pause):
            jid = self.approved(meta={"route": end.__name__}, reuse=False)
            saved = tuple(self.signature(jid))
            self.assertTrue(end(jid))
            self.assertIsNone(self.signature(jid)["signature"])
            self.forge_back(jid, saved)
            self.assertFalse(self.may_run(jid), end.__name__)

    def test_a_resumed_paid_job_asks_again_and_the_new_yes_works(self):
        jid = self.approved()
        self.store.pause(jid)
        self.assertTrue(self.store.resume(jid))
        self.assertEqual(self.store.get(jid)["state"], "needs-approval")
        self.assertTrue(self.store.approve(jid))
        self.assertTrue(self.may_run(jid))
        self.assertFalse(self.may_run(jid), "one run for each yes")

    def test_approving_again_after_a_failed_run_works(self):
        jid = self.approved()
        self.assertTrue(self.may_run(jid))
        self.store.db.execute("UPDATE jobs SET state='needs-approval', approved=0 WHERE id=?", (jid,))
        self.assertTrue(self.store.approve(jid))
        self.assertTrue(self.may_run(jid))

    def test_a_job_that_needed_a_yes_is_never_put_back_in_line(self):
        jid = self.approved()
        self.store.claim("main-pc", ["llm.claude"])
        self.assertFalse(self.store.requeue(jid))
        self.assertEqual(self.store.get(jid)["state"], "running")

    def test_a_locked_file_does_not_lock_the_queue_for_good(self):
        real = self.store.db

        class Busy:
            def execute(self, *a):
                raise sqlite3.OperationalError("database is locked")

        self.store.db = Busy()
        with self.assertRaises(sqlite3.OperationalError):
            with self.store._tx():
                pass
        self.store.db = real
        got = []
        thread = threading.Thread(target=lambda: got.append(self.store.lock.acquire(timeout=1)))
        thread.start()
        thread.join()
        self.assertEqual(got, [True])

    def test_a_claim_reports_the_fence_it_took(self):
        self.store.submit("llm.local", {"prompt": "x"})
        seen = []
        real = self.store.get
        with mock.patch.object(self.store, "get", lambda jid: seen.append(self.store.db.in_transaction) or real(jid)):
            self.assertEqual(self.store.claim("main-pc", ["llm.local"])["fence"], 1)
        self.assertEqual(seen, [True], "read before another thread can move the job")

    def test_two_projects_do_not_share_a_cached_answer(self):
        one = self.store.submit("llm.claude", {"prompt": "same"}, meta={"project": "a", "stage": "s"})
        two = self.store.submit("llm.claude", {"prompt": "same"}, meta={"project": "b", "stage": "s"})
        self.assertNotEqual(one, two)
        self.assertEqual(self.store.submit("llm.claude", {"prompt": "same"}, meta={"project": "a", "stage": "s"}), one)


if __name__ == "__main__":
    unittest.main()
