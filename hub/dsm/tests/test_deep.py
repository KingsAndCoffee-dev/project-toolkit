import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dsm import caps, deep
from dsm.store import Store


def finds(n, tag):
    return "Status: pass: %d found\n" % n + "".join(
        f"- [GitHub repository] {tag}{i}\n    https://github.com/x/{tag}{i}\n    facts\n" for i in range(n))


class DeepResearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = Store(self.root / "q.db", caps.CAPS)
        self.addCleanup(self.store.db.close)
        both = mock.patch.object(deep, "installed", lambda: deep.MODELS)
        both.start()
        self.addCleanup(both.stop)

    def waiting(self):
        return [j for j in self.store.recent(20) if j["state"] in ("needs-approval", "waiting")]

    def test_thin_result_asks_both_models_and_loops_with_their_leads(self):
        out = deep.research("game menu layout", self.root, store=self.store, search=lambda r, q: finds(0, "a"))
        self.assertIn("0 of 25", out["output"])
        jobs = {j["cap"]: j for j in self.waiting()}
        self.assertEqual(set(jobs), {"llm.codex", "llm.antigravity", "research.follow"})

        self.store.approve(jobs["llm.codex"]["id"])
        got = self.store.claim("main-pc", ["llm.codex"])
        self.store.finish(got["id"], got["fence"], True, "QUERY: gamepad focus\nSOURCE: https://example.org/a", "")
        self.store.cancel(jobs["llm.antigravity"]["id"])
        follow = self.store.get(jobs["research.follow"]["id"])
        self.assertEqual(follow["state"], "ready")  # one answer is enough

        asked = []
        out = deep.research("game menu layout", self.root, 2, follow["args"]["leads"].split(","), self.store,
                            lambda r, q: asked.append(q) or finds(9, q.replace(" ", "")))
        self.assertEqual(asked[0], "gamepad focus")
        self.assertIn("NOT checked:\n- https://example.org/a", out["output"])
        self.assertTrue(out["output"].startswith("Status: pass"))

    def test_a_usable_but_short_result_asks_no_paid_model(self):
        # one page of nine finds is under the target of 25, but enough to work from
        out = deep.research("game menu layout", self.root, store=self.store, search=lambda r, q: finds(9, "same"))
        self.assertEqual(self.waiting(), [])
        self.assertIn("Status: partial: 9 of 25", out["output"])

    def test_a_model_this_computer_lacks_is_not_asked(self):
        with mock.patch.object(deep, "installed", lambda: ("llm.antigravity",)):
            out = deep.research("game menu layout", self.root, store=self.store, search=lambda r, q: finds(0, "a"))
        self.assertEqual({j["cap"] for j in self.waiting()}, {"llm.antigravity", "research.follow"})
        self.assertNotIn("Codex", out["output"])

    def test_with_no_model_installed_nothing_is_queued(self):
        with mock.patch.object(deep, "installed", lambda: ()):
            deep.research("game menu layout", self.root, store=self.store, search=lambda r, q: finds(0, "a"))
        self.assertEqual(self.waiting(), [])

    def test_enough_finds_queues_nothing(self):
        deep.research("game menu layout", self.root, store=self.store, search=lambda r, q: finds(9, q.replace(" ", "")))
        self.assertEqual(self.waiting(), [])


class AngleTests(unittest.TestCase):
    def test_key_phrases_come_before_modifiers(self):
        self.assertEqual(deep.angles("how to make a game menu, with button layout", [], [])[:2], ["game menu", "button layout"])


if __name__ == "__main__":
    unittest.main()
