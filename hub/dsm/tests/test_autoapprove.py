import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dsm import autoapprove, caps
from dsm.store import Store


class AutoApproveTests(unittest.TestCase):
    def test_only_research_jobs_only_while_on(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            store = Store(home / "q.db", caps.CAPS)
            try:
                research = store.submit("llm.codex", {"prompt": "a"}, meta={"auto": "research"})
                typed = store.submit("llm.codex", {"prompt": "b"})
                autoapprove.tick(store, home)
                self.assertEqual(store.get(research)["state"], "needs-approval")  # off by default
                autoapprove.turn(home, True)
                autoapprove.tick(store, home)
                self.assertEqual(store.get(research)["state"], "ready")
                self.assertEqual(store.get(typed)["state"], "needs-approval")
                self.assertEqual(autoapprove.status(home)["left"], autoapprove.MAX_JOBS - 1)
                self.assertFalse(autoapprove.turn(home, False)["on"])
            finally:
                store.db.close()


if __name__ == "__main__":
    unittest.main()
