"""LOOKUP HOOK: your shelf before a search, every search kept, and never a trap."""

from __future__ import annotations
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from support import TOOLS, make_repo, run, write  # noqa: E402
import answer_cache as ac  # noqa: E402
import lookup_hook as lh  # noqa: E402
import toolkit  # noqa: E402

Q = "how do I undo my last git commit but keep the changes"


class HookTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / ".toolkit").mkdir()
        self.store = ac.store_dir(self.root)

    def pre(self, query: str = Q, tool: str = "WebSearch", now: float | None = None):
        return lh.decide({"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {"query": query}, "cwd": str(self.root)}, now)

    def post(self, response, query: str = Q, tool: str = "WebSearch"):
        return lh.decide({"hook_event_name": "PostToolUse", "tool_name": tool, "tool_input": {"query": query},
                          "tool_response": response, "cwd": str(self.root)})

    def reason(self, out) -> str:
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        return out["hookSpecificOutput"]["permissionDecisionReason"]

    def test_a_miss_lets_the_search_through(self) -> None:
        self.assertIsNone(self.pre())

    def test_a_fresh_saved_answer_is_handed_over_with_its_label(self) -> None:
        ac.save(self.root, self.store, "research", Q, "Run git reset --soft HEAD~1.", [["Git", "https://git-scm.com/docs/git-reset"]])
        text = self.reason(self.pre())
        self.assertIn("git reset --soft HEAD~1", text)
        self.assertIn("NOT verified", text)
        self.assertIn("https://git-scm.com/docs/git-reset", text)
        self.assertIn("repeat the same search", text)

    def test_the_second_try_always_goes_through_so_nobody_is_trapped(self) -> None:
        ac.save(self.root, self.store, "research", Q, "Run git reset --soft HEAD~1.")
        now = time.time()
        self.assertIsNotNone(self.pre(now=now))
        self.assertIsNone(self.pre(now=now + 5))
        self.assertIsNotNone(self.pre(now=now + lh.ONCE_WINDOW + 5))  # offered again later

    def test_reworded_searches_match_but_a_different_version_does_not(self) -> None:
        ac.save(self.root, self.store, "research", "how do I create a python 3.12 virtual environment", "use venv")
        self.assertIsNotNone(self.pre("create a python 3.12 virtual environment, how do I"))
        self.assertIsNone(self.pre("how do I create a python 3.9 virtual environment"))

    def test_stale_answers_are_not_handed_over(self) -> None:
        ac.save(self.root, self.store, "research", Q, "old answer")
        path = next(self.store.glob("*.json"))
        row = json.loads(path.read_text(encoding="utf-8"))
        row["saved_at"] -= 60 * 86400
        path.write_text(json.dumps(row), encoding="utf-8")
        self.assertIsNone(self.pre())

    def test_an_approved_tool_is_offered_but_a_pending_one_is_not(self) -> None:
        src = write(self.root / "src", "t.py", "print(1)\n").parent
        lib = lambda *a: run("library.py", "--root", str(self.root), *a, cwd=self.root)  # noqa: E731
        lib("add", "secret-scanner", "--from-folder", str(src), "--licence", "MIT", "--summary", "scan files for leaked secrets", "--run", "python3 {dir}/t.py")
        self.assertIsNone(self.pre("scan files for leaked secrets in my repo"))
        lib("approve", "secret-scanner", "--yes")
        self.assertIn("secret-scanner", self.reason(self.pre("scan files for leaked secrets in my repo")))
        self.assertIsNone(self.pre("leaked weather forecast"))  # one matching word is not enough

    def test_only_listed_tools_and_enabled_hooks_act(self) -> None:
        ac.save(self.root, self.store, "research", Q, "answer")
        self.assertIsNone(self.pre(tool="Bash"))
        self.assertIsNone(self.pre(tool="WebFetch"))
        write(self.root, ".toolkit/lookup.json", json.dumps({"tools": ["WebSearch", "WebFetch"]}))
        self.assertIsNotNone(self.pre(tool="WebFetch"))
        write(self.root, ".toolkit/lookup.json", json.dumps({"enabled": False}))
        self.assertIsNone(self.pre())

    def test_short_or_trivial_queries_are_left_alone(self) -> None:
        ac.save(self.root, self.store, "research", "python", "snake")
        self.assertIsNone(self.pre("python"))

    def test_after_a_search_the_result_is_saved_unverified_with_its_links(self) -> None:
        self.post({"content": "To undo a commit run git reset --soft HEAD~1. See https://git-scm.com/docs/git-reset and https://example.org/guide for more detail on resets."})
        entry = ac.find(self.store, Q)[0]
        self.assertEqual((entry["kind"], entry["verified"]), ("search", False))
        self.assertEqual([u for _, u in entry["sources"]], ["https://git-scm.com/docs/git-reset", "https://example.org/guide"])
        self.assertEqual(entry["ttl_days"], 14)

    def test_the_loop_a_search_today_is_free_tomorrow(self) -> None:
        self.assertIsNone(self.pre())
        self.post("Use git reset --soft HEAD~1 to undo the last commit and keep your changes staged. Docs: https://git-scm.com/docs/git-reset")
        self.assertIn("git reset --soft", self.reason(self.pre(now=time.time() + 1)))

    def test_odd_response_shapes_are_handled(self) -> None:
        long = "Run git reset --soft HEAD~1 to undo the last commit but keep the changes in your working tree. " * 2
        for shape in (long, {"results": [{"content": long}]}, [{"text": long}], {"output": long}):
            with self.subTest(type(shape).__name__):
                for f in self.store.glob("*.json"):
                    f.unlink()
                self.post(shape)
                self.assertIsNotNone(ac.find(self.store, Q)[0])

    def test_errors_empty_results_and_private_content_are_not_saved(self) -> None:
        self.post({"is_error": True, "content": "x" * 200})
        self.post("too short")
        self.post("Your password is hunter2 and the card number is 4111 1111 1111 1111; keep it somewhere safe for later please " * 2)
        self.assertEqual(list(self.store.glob("*.json")) if self.store.exists() else [], [])

    def test_it_fails_open_on_garbage(self) -> None:
        self.assertIsNone(lh.decide({"hook_event_name": "PreToolUse", "tool_name": "WebSearch", "tool_input": None, "cwd": "/nonexistent/place"}))
        self.assertIsNone(lh.decide({}))
        done = subprocess.run([sys.executable, str(TOOLS / "lookup_hook.py")], input="not json", capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stdout), (0, ""))

    def test_the_script_speaks_claude_codes_format_end_to_end(self) -> None:
        ac.save(self.root, self.store, "research", Q, "Run git reset --soft HEAD~1.")
        event = {"hook_event_name": "PreToolUse", "tool_name": "WebSearch", "tool_input": {"query": Q}, "cwd": str(self.root)}
        done = subprocess.run([sys.executable, str(TOOLS / "lookup_hook.py")], input=json.dumps(event), capture_output=True, text=True)
        out = json.loads(done.stdout)["hookSpecificOutput"]
        self.assertEqual((out["hookEventName"], out["permissionDecision"]), ("PreToolUse", "deny"))
        self.assertIn("git reset", out["permissionDecisionReason"])

    def test_the_stats_count_what_the_hook_saved(self) -> None:
        ac.save(self.root, self.store, "research", Q, "x" * 800)
        self.pre()
        self.assertIn("1 of 1 lookups", ac.stats_text(self.root))
        self.assertIn("200 answer tokens", ac.stats_text(self.root))


class WiringTests(unittest.TestCase):
    def test_the_example_settings_register_both_phases(self) -> None:
        cfg = json.loads((TOOLS.parent / "templates/hooks/claude-settings.example.json").read_text(encoding="utf-8"))
        for phase in ("PreToolUse", "PostToolUse"):
            commands = [h["command"] for block in cfg["hooks"][phase] for h in block["hooks"]]
            self.assertTrue(any("lookup_hook.py" in c for c in commands), phase)
        self.assertTrue(any("agent_hooks.py" in h["command"] for b in cfg["hooks"]["PreToolUse"] for h in b["hooks"]))

    def test_health_says_whether_searches_check_the_shelf_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = make_repo(Path(tmp) / "p", {"a.txt": "a\n"})
            toolkit.setup(proj)
            titles = lambda: [i["title"] for i in toolkit.health(proj)["items"]]  # noqa: E731
            self.assertIn("Web searches do not check your saved answers first", titles())
            write(proj, ".claude/settings.json", (TOOLS.parent / "templates/hooks/claude-settings.example.json").read_text(encoding="utf-8"))
            self.assertIn("Web searches check your saved answers first", titles())


if __name__ == "__main__":
    unittest.main()
