import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dsm import share


class ShareTest(unittest.TestCase):
    def state(self):
        return {"computers": {"MSI": "main-pc"}, "nodes": {}, "busy": {}, "slots": {}, "jobs": [], "activity": []}

    def snapshot(self):
        job = {"id": 7, "cap": "llm.local", "state": "running", "args": {"prompt": "write notes"}, "started": 5.0, "finished": None}
        return share.snapshot("MAIN-PC", {"Online": True}, {"gpu": 1}, {"gpu": 1}, [job], [])

    def test_the_other_computer_appears_read_only(self):
        with tempfile.TemporaryDirectory() as home:
            path = Path(home) / "peer.json"
            share.receive(json.dumps(self.snapshot()), path)
            state = share.merge(self.state(), path)
            self.assertEqual(state["computers"], {"MSI": "main-pc", "MAIN-PC": "peer"})
            self.assertTrue(state["nodes"]["MAIN-PC"]["Online"])
            self.assertEqual(state["busy"]["peer"], {"gpu": 1})
            self.assertEqual(state["jobs"], [])  # nothing from the other computer can be approved here
            self.assertEqual((state["activity"][0]["worker"], state["activity"][0]["title"]),
                             ("peer", "MAIN-PC #7 llm.local write notes"))

    def test_an_old_copy_is_ignored(self):
        with tempfile.TemporaryDirectory() as home:
            path = Path(home) / "peer.json"
            share.receive(json.dumps(self.snapshot()), path)
            os.utime(path, (0, 0))
            self.assertEqual(share.merge(self.state(), path), self.state())

    def test_junk_is_not_stored(self):
        with tempfile.TemporaryDirectory() as home:
            path = Path(home) / "peer.json"
            share.receive("not json", path)
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
