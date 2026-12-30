import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsm import caps, local, router, share  # noqa: E402
from dsm.store import Store  # noqa: E402


def fresh() -> Store:
    return Store(Path(tempfile.mkdtemp()) / "queue.db", caps.CAPS)


class SortTests(unittest.TestCase):
    def test_local_model_decides_only_unclear_requests(self):
        asked = []

        def sort(text):
            asked.append(text)
            return "general"

        with mock.patch.object(caps, "find_agy", return_value="agy"):
            self.assertEqual(router.route("how should we structure the code of conduct", sort)[0], "llm.antigravity")
            self.assertEqual(router.route("summarize this note", sort)[0], "llm.local")
            self.assertEqual(router.route("codex: fix it", sort)[0], "llm.codex")
        self.assertEqual(len(asked), 1)

    def test_small_and_code_answers_are_followed(self):
        self.assertEqual(router.route("give me three names for a boat", lambda t: "small")[0], "llm.local")
        self.assertEqual(router.route("my loop never ends", lambda t: "code")[0], "llm.codex")

    def test_no_answer_falls_back_to_keywords(self):
        self.assertEqual(router.route("fix the bug in the login", lambda t: None)[0], "llm.codex")

    def test_sort_job_reads_one_word_and_gives_up_quietly(self):
        home = Path(tempfile.mkdtemp())
        with mock.patch.object(local, "_ask", return_value='{"kind": "code"}'):
            self.assertEqual(local.sort_job(home, "x"), "code")
        for bad in ('{"kind": "maybe"}', '{"kind": ["code"]}', '{"ki', '[]', '{}', ''):
            with mock.patch.object(local, "_ask", return_value=bad):
                self.assertIsNone(local.sort_job(home, "x"), bad)
        with mock.patch.object(local, "_ask", return_value=" Code."):
            self.assertEqual(local.sort_job(home, "x"), "code")
        with mock.patch.object(local, "_ask", return_value="I think it is hard to say"):
            self.assertIsNone(local.sort_job(home, "x"))
        with mock.patch.object(local, "_ask", side_effect=OSError("down")):
            self.assertIsNone(local.sort_job(home, "x"))


class DeferTests(unittest.TestCase):
    def test_a_new_draft_is_held_for_the_desktop_but_not_an_old_one(self):
        store = fresh()
        store.submit("llm.local", {"prompt": "a"})
        self.assertIsNone(store.claim("main-pc", ["llm.local"], defer=(("llm.local",), 8)))
        self.assertIsNotNone(store.claim("peer", ["llm.local"]))
        second = store.submit("llm.local", {"prompt": "b"})
        store.db.execute("UPDATE jobs SET created=created-9 WHERE id=?", (second,))
        self.assertEqual(store.claim("main-pc", ["llm.local"], defer=(("llm.local",), 8))["id"], second)

    def test_peer_is_free_only_with_a_recent_idle_copy(self):
        path = Path(tempfile.mkdtemp()) / "peer.json"
        self.assertFalse(share.peer_free(path))
        path.write_text(json.dumps({"name": "MAIN-PC", "busy": {"gpu": 0}}), encoding="utf-8")
        self.assertTrue(share.peer_free(path))
        path.write_text(json.dumps({"name": "MAIN-PC", "busy": {"gpu": 1}}), encoding="utf-8")
        self.assertFalse(share.peer_free(path))


class ScoreTests(unittest.TestCase):
    def rated(self, store, cap, good, times):
        for i in range(times):
            jid = store.submit(cap, {"prompt": f"{cap}{good}{i}"}, meta={"kind": "general"})
            store.approve(jid)
            job = store.claim("main-pc", [cap])
            store.finish(jid, job["fence"], True, "answer")
            self.assertTrue(store.rate(jid, good))

    def test_keep_and_discard_are_counted_and_only_finished_model_jobs_count(self):
        store = fresh()
        self.rated(store, "llm.codex", True, 2)
        self.rated(store, "llm.codex", False, 1)
        self.assertEqual(store.scores(), {"general": {"llm.codex": [2, 3]}})
        self.assertFalse(store.rate(store.submit("llm.codex", {"prompt": "open"}), True))

    def test_a_clearly_better_model_takes_over_and_claude_is_never_promoted(self):
        with mock.patch.object(caps, "find_agy", return_value="agy"):
            worse = {"general": {"llm.antigravity": [1, 5], "llm.codex": [5, 5], "llm.claude": [9, 9]}}
            self.assertEqual(router.route("plan the spring launch", scores=worse)[0], "llm.codex")
            few = {"general": {"llm.antigravity": [0, 2], "llm.codex": [2, 2]}}
            self.assertEqual(router.route("plan the spring launch", scores=few)[0], "llm.antigravity")


class ExpiryTests(unittest.TestCase):
    def test_unapproved_jobs_expire_after_a_day(self):
        store = fresh()
        old = store.submit("llm.codex", {"prompt": "old"})
        new = store.submit("llm.codex", {"prompt": "new"})
        store.db.execute("UPDATE events SET at=at-90000 WHERE job=?", (old,))
        store.expire()
        self.assertEqual(store.get(old)["state"], "cancelled")
        self.assertIn("expired", store.get(old)["error"])
        self.assertEqual(store.get(new)["state"], "needs-approval")


class ResearchPrefix(unittest.TestCase):
    def test_research_prefix_is_honoured(self):
        cap, args, _ = router.route("research: new small open weight models")
        self.assertEqual((cap, args), ("research.search", {"query": "new small open weight models"}))


if __name__ == "__main__":
    unittest.main()
