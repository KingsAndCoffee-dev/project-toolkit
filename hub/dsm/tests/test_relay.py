import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dsm import caps, share
from dsm.store import Store


class RelayTest(unittest.TestCase):
    """The second computer's drafts, run on the first and answered back."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.msi = Store(Path(self.dir.name) / "msi.db", caps.CAPS)
        self.pc = Store(Path(self.dir.name) / "pc.db", caps.CAPS)
        self.addCleanup(self.msi.db.close)
        self.addCleanup(self.pc.db.close)

    def test_a_waiting_draft_goes_over_and_the_answer_comes_back(self):
        jid = self.msi.submit("llm.local", {"prompt": "one line about blue"})
        relay = share.Relay()
        relay.accept(self.pc, share.serve(self.msi, {"take": 1}))
        self.assertEqual((self.msi.get(jid)["state"], self.msi.get(jid)["worker"]), ("running", "peer"))
        [mine] = relay.held
        self.assertEqual(self.pc.get(mine)["args"], {"prompt": "one line about blue"})
        self.assertEqual(relay.outgoing(self.pc, free=True)["take"], 0)  # one at a time
        job = self.pc.claim("main-pc", ["llm.local"])
        self.pc.finish(mine, job["fence"], True, "blue is calm")
        sent = relay.outgoing(self.pc, free=True)
        relay.accept(self.pc, share.serve(self.msi, sent), sent)
        self.assertEqual((self.msi.get(jid)["state"], self.msi.get(jid)["output"]), ("done", "blue is calm"))
        self.assertEqual(relay.held, {})

    def test_only_drafting_is_ever_handed_over(self):
        self.msi.submit("sys.info", {})
        self.msi.submit("llm.draft", {"prompt": "runs code, needs a yes"})
        self.assertEqual(share.serve(self.msi, {"take": 5})["jobs"], [])
        relay = share.Relay()
        relay.accept(self.pc, {"jobs": [{"id": 1, "fence": 1, "cap": "llm.codex", "prompt": "x"},
                                        {"id": 2, "fence": 1, "cap": "llm.local", "prompt": 5}, "junk"]})
        self.assertEqual((relay.held, self.pc.recent(5)), ({}, []))

    def test_nothing_is_taken_while_busy(self):
        self.msi.submit("llm.local", {"prompt": "hi"})
        self.assertEqual(share.serve(self.msi, share.Relay().outgoing(self.pc, free=False))["jobs"], [])

    def test_an_answer_that_missed_its_lease_is_ignored(self):
        jid = self.msi.submit("llm.local", {"prompt": "hi"})
        self.msi.claim("peer", ["llm.local"], lease=-1)
        self.msi.expire()
        share.serve(self.msi, {"results": [{"id": jid, "fence": 1, "ok": True, "output": "late", "error": ""}]})
        self.assertNotEqual(self.msi.get(jid)["state"], "done")


if __name__ == "__main__":
    unittest.main()
