"""ANSWER CACHE: asking twice costs once; old or unchecked answers are labeled; private data is never kept."""
import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import answer_cache as ac
import gemini_cli
import toolkit
from support import TOOLS, make_repo, run, write

spec = importlib.util.spec_from_file_location("agent_hooks", TOOLS / "agent_hooks.py")
hooks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hooks)


class ShelfMatchTests(unittest.TestCase):
    def test_only_whole_words_suggest_a_tool(self) -> None:
        import library
        shelf = [({"name": n, "summary": s, "tags": []}, None, False) for n, s in
                 [("computing-paper", "offline computing of characters"), ("tool-matcher", "match tools to a task")]]
        with mock.patch.object(library, "all_entries", lambda _store: shelf), mock.patch.object(library, "switched_off", lambda _root: set()):
            found = ac.find_tools(Path("."), "turn off the noisy tool they put there", min_words=1)
        self.assertEqual([e["name"] for e in found], ["tool-matcher"])  # "off" is not "offline", "put" is not "computing"


class CacheCoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.store = ac.store_dir(self.root)

    def put(self, q: str, a: str = "Use venv.", kind: str = "research", **kw) -> str:
        return ac.save(self.root, self.store, kind, q, a, **kw)

    def test_exact_and_reworded_questions_hit_but_different_numbers_do_not(self) -> None:
        self.put("How do I create a Python 3.12 virtual environment?")
        self.assertEqual(ac.get(self.root, self.store, "How do I create a Python 3.12 virtual environment?", "research")[1], "fresh")
        self.assertEqual(ac.get(self.root, self.store, "create a python 3.12 virtual environment, how do I?", "research")[1], "fresh")
        self.assertEqual(ac.get(self.root, self.store, "How do I create a Python 3.9 virtual environment?", "research")[1], "miss")
        self.assertEqual(ac.get(self.root, self.store, "What is the capital of France?", "research")[1], "miss")

    def test_cache_preserves_numbers_and_negation(self):
        q = "deploy version 2 using local project defaults safely today"
        self.put(q)
        for other in (q.replace("2", "3"), "do not " + q):
            self.assertEqual(ac.get(self.root, self.store, other, "research")[1], "miss")

    def test_kinds_do_not_mix(self) -> None:
        self.put("what is a virtual environment in python", kind="ask")
        self.assertEqual(ac.get(self.root, self.store, "what is a virtual environment in python", "research")[1], "miss")

    def test_stale_answers_are_not_served_silently(self) -> None:
        self.put("latest stable node release version number", ttl=30)
        path = next(self.store.glob("*.json"))
        row = json.loads(path.read_text(encoding="utf-8"))
        row["saved_at"] -= 40 * 86400
        path.write_text(json.dumps(row), encoding="utf-8")
        entry, state = ac.get(self.root, self.store, "latest stable node release version number", "research")
        self.assertEqual(state, "stale")
        self.assertIn("STALE", ac.describe(entry))
        self.assertEqual(ac.get(self.root, self.store, "latest stable node release version number", "research", allow_stale=True)[1], "stale")

    def test_private_or_secret_content_is_never_saved(self) -> None:
        self.assertEqual(self.put("what is my password reset flow for bank login", "ok"), "private")
        self.assertEqual(self.put("how to use this key", "use sk-" + "a" * 30), "private")
        self.assertEqual(self.put("contact for help", "write to me@example.com"), "private")
        self.assertEqual(self.put("   ", "x"), "empty")
        self.assertEqual(list(self.store.glob("*.json")) if self.store.exists() else [], [])

    def test_saved_answers_say_they_are_unverified_until_a_person_checks(self) -> None:
        self.put("how do I undo my last git commit safely")
        entry = ac.find(self.store, "how do I undo my last git commit safely")[0]
        self.assertIn("NOT verified", ac.describe(entry))
        done = run("answer_cache.py", "--root", str(self.root), "verify", entry["id"], cwd=self.root)
        self.assertEqual(done.returncode, 0)
        self.assertIn("checked by a person", ac.describe(ac.find(self.store, "how do I undo my last git commit safely")[0]))

    def test_stats_estimate_tokens_not_paid_again(self) -> None:
        self.put("how do I read a file in python", "x" * 400)
        ac.get(self.root, self.store, "how do I read a file in python", "research")
        ac.get(self.root, self.store, "how do I read a file in python", "research")
        ac.get(self.root, self.store, "something never saved before", "research")
        text = ac.stats_text(self.root)
        self.assertIn("2 of 3 lookups", text)
        self.assertIn("200 answer tokens", text)

    def test_re_saving_keeps_the_hit_count_and_resets_verification(self) -> None:
        self.put("how do I read a file in python", "old")
        ac.get(self.root, self.store, "how do I read a file in python", "research")
        self.put("how do I read a file in python", "new answer")
        entry = ac.find(self.store, "how do I read a file in python")[0]
        self.assertEqual((entry["hits"], entry["answer"], entry["verified"]), (1, "new answer", False))

    def test_prune_removes_only_stale(self) -> None:
        self.put("question one about git branches", ttl=1)
        self.put("question two about git tags", ttl=3650)
        for path in self.store.glob("*.json"):
            row = json.loads(path.read_text(encoding="utf-8"))
            row["saved_at"] -= 5 * 86400
            path.write_text(json.dumps(row), encoding="utf-8")
        run("answer_cache.py", "--root", str(self.root), "prune", cwd=self.root)
        self.assertEqual(len(list(self.store.glob("*.json"))), 1)

    def test_lookup_checks_stored_tools_before_saved_answers(self) -> None:
        src = write(self.root / "src", "t.py", "print(1)\n").parent
        library_cmd = lambda *a: run("library.py", "--root", str(self.root), *a, cwd=self.root)
        library_cmd("add", "scanner", "--from-folder", str(src), "--licence", "MIT", "--summary", "scan for secret files", "--run", "python3 {dir}/t.py")
        library_cmd("approve", "scanner", "--yes")
        self.put("how to scan for secret files in a repo")
        done = run("answer_cache.py", "--root", str(self.root), "lookup", "scan for secret files", cwd=self.root)
        self.assertIn("Status: tool", done.stdout)
        other = run("answer_cache.py", "--root", str(self.root), "lookup", "how to undo a merge", cwd=self.root)
        self.assertIn("Status: miss", other.stdout)
        saved = run("answer_cache.py", "--root", str(self.root), "lookup", "how to scan for secret files in a repo", cwd=self.root)
        self.assertTrue("Status: tool" in saved.stdout or "Status: hit" in saved.stdout)

    def test_the_cli_round_trip(self) -> None:
        put = run("answer_cache.py", "--root", str(self.root), "put", "how do I list files in bash", "--answer", "Use ls.", "--source", "https://e.example/ls", cwd=self.root)
        self.assertEqual(put.returncode, 0)
        got = run("answer_cache.py", "--root", str(self.root), "get", "how do I list files in bash", cwd=self.root)
        self.assertIn("Use ls.", got.stdout)
        self.assertIn("https://e.example/ls", got.stdout)
        self.assertIn("NOT verified", got.stdout)


class GeminiIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.calls = 0
        self.mode = "ok"
        self._orig = (gemini_cli.load_key, gemini_cli.fetch_research, gemini_cli.fetch_ask)
        self.has_key = True

        def fake(model, q, key):
            self.calls += 1
            if self.mode == "offline":
                raise urllib.error.URLError("no route")
            return "Use a venv.", [["Docs", "https://docs.example/venv"]]
        gemini_cli.load_key = lambda: "key" if self.has_key else None
        gemini_cli.fetch_research = gemini_cli.fetch_ask = fake
        self.addCleanup(lambda: setattr(gemini_cli, "load_key", self._orig[0]))
        self.addCleanup(lambda: setattr(gemini_cli, "fetch_research", self._orig[1]))
        self.addCleanup(lambda: setattr(gemini_cli, "fetch_ask", self._orig[2]))

    def ask(self, q: str, kind: str = "research", fresh: bool = False):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = gemini_cli.answer(kind, q, "m", fresh, self.root)
        return code, out.getvalue(), err.getvalue()

    def test_second_ask_is_free_and_needs_no_key_or_network(self) -> None:
        self.assertEqual(self.ask("how do I make a python virtual environment")[0], 0)
        self.assertEqual(self.calls, 1)
        self.has_key = False
        self.mode = "offline"
        code, out, err = self.ask("how do I make a python virtual environment")
        self.assertEqual((code, self.calls), (0, 1))
        self.assertIn("Use a venv.", out)
        self.assertIn("https://docs.example/venv", out)
        self.assertIn("NOT verified", err)

    def test_fresh_asks_again_and_refreshes_the_saved_answer(self) -> None:
        self.ask("how do I make a python virtual environment")
        self.ask("how do I make a python virtual environment", fresh=True)
        self.assertEqual(self.calls, 2)

    def test_expired_answer_is_refreshed_online_and_used_with_a_warning_offline(self) -> None:
        self.ask("how do I make a python virtual environment")
        path = next(ac.store_dir(self.root).glob("*.json"))
        row = json.loads(path.read_text(encoding="utf-8"))
        row["saved_at"] -= 40 * 86400
        path.write_text(json.dumps(row), encoding="utf-8")
        self.mode = "offline"
        code, out, err = self.ask("how do I make a python virtual environment")
        self.assertEqual(code, 0)
        self.assertIn("Offline", err)
        self.assertIn("STALE", err)
        self.assertIn("Use a venv.", out)

    def test_offline_with_nothing_saved_is_a_clear_error_not_a_crash(self) -> None:
        self.mode = "offline"
        code, out, err = self.ask("a question nobody ever saved")
        self.assertEqual(code, 6)
        self.assertIn("nothing is saved", err)

    def test_private_questions_are_blocked_before_anything_is_saved_or_sent(self) -> None:
        code, out, err = self.ask("what is my bank routing number")
        self.assertEqual((code, self.calls), (3, 0))


class IntegrationTests(unittest.TestCase):
    def test_agents_cannot_verify_their_own_answers(self) -> None:
        decide = lambda c: hooks.decide({"tool_name": "Bash", "tool_input": {"command": c}})[0]
        self.assertEqual(decide("python3 toolkit/tools/answer_cache.py verify abc123"), "deny")
        self.assertEqual(decide("python3 toolkit/tools/answer_cache.py lookup how to x"), "allow")
        self.assertEqual(decide("python3 toolkit/tools/answer_cache.py put q --answer a"), "allow")

    def test_window_shows_unchecked_answers_and_marks_one_only_when_told(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = make_repo(Path(tmp) / "p", {"a.txt": "a\n"})
            ac.save(proj, ac.store_dir(proj), "research", "how do I undo a git commit", "git reset --soft HEAD~1", [["Git", "https://git.example"]])
            res = toolkit.answers_view(proj)
            self.assertEqual(res["approve"]["action"], "answers")
            self.assertIn("git reset", list(res["files"].values())[0])
            self.assertIn("NOT verified", ac.describe(ac.find(ac.store_dir(proj), "how do I undo a git commit")[0]))
            toolkit.answers_view(proj, confirmed=True, name=res["approve"]["name"])
            self.assertIn("checked by a person", ac.describe(ac.find(ac.store_dir(proj), "how do I undo a git commit")[0]))
            self.assertNotIn("approve", toolkit.answers_view(proj))

    def test_health_mentions_unchecked_answers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = make_repo(Path(tmp) / "p", {"a.txt": "a\n"})
            toolkit.setup(proj)
            ac.save(proj, ac.store_dir(proj), "ask", "how do I squash commits in git", "git rebase -i")
            titles = [i["title"] for i in toolkit.health(proj)["items"]]
            self.assertTrue(any("have not been checked by a person" in t for t in titles), titles)

    def test_template_points_agents_at_the_cache(self) -> None:
        text = (TOOLS.parent / "templates" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("answer_cache.py lookup", text)
        self.assertIn("verify an answer yourself", text)


class OrderMatters(unittest.TestCase):
    def test_opposite_directions_are_different_questions(self) -> None:
        a, b = "migrate postgres to mysql", "migrate mysql to postgres"
        self.assertNotEqual(ac.entry_id("ask", a), ac.entry_id("ask", b))
        self.assertFalse(ac.similar(a, b))


if __name__ == "__main__":
    unittest.main()
