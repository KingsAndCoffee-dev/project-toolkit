"""Home's "Working now" picture and the Chat page's list of AIs."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2] / "icm-actuator")]

from dsm import providers, working  # noqa: E402

NOW = 1_000_000.0


class WorkingTests(unittest.TestCase):
    def test_a_chat_shows_its_project_model_and_the_helpers_it_called(self):
        with tempfile.TemporaryDirectory() as tmp:
            logs = Path(tmp) / ".claude" / "projects" / "c--x"
            helpers = logs / "abcd1234-0000" / "subagents"
            helpers.mkdir(parents=True)

            def log(path, model):
                path.write_text(json.dumps({"cwd": "C:\\work\\bake-shop\\.claude\\worktrees\\w1",
                                            "message": {"model": model}}) + "\n", encoding="utf-8")

            log(logs / "abcd1234-0000.jsonl", "claude-opus-5")
            log(helpers / "agent-1.jsonl", "claude-haiku-5")
            (helpers / "agent-1.meta.json").write_text(json.dumps({"description": "Find the menu"}), encoding="utf-8")
            entry = {"id": "17-1-abcd1234", "title": "Claude: add a menu", "cap": "llm.claude", "state": "running", "at": NOW}
            with mock.patch.object(working, "windows", lambda now: []), mock.patch.object(working, "QUIET", 10**10):
                out = working.view([], [entry], Path(tmp), now=working.time.time())
        self.assertEqual([p["name"] for p in out["projects"]], ["bake-shop"])
        rows = {r["who"]: r["job"] for r in out["projects"][0]["rows"]}
        self.assertEqual(rows, {"Claude Opus": "Main chat: add a menu", "Claude Haiku": "Helper: Find the menu"})

    def test_jobs_name_the_ai_or_plain_code_and_old_ones_drop_off(self):
        queued = [{"cap": "llm.codex", "state": "needs-approval", "args": {"prompt": "why"}, "created": NOW},
                  {"cap": "git.status", "state": "done", "args": {"path": "bake-shop"}, "finished": NOW - 5},
                  {"cap": "sys.info", "state": "done", "args": {}, "finished": NOW - working.RECENT - 1}]
        with mock.patch.object(working, "windows", lambda now: []):
            out = working.view(queued, [], Path("nowhere"), now=NOW)
        found = {p["name"]: [(r["who"], r["state"]) for r in p["rows"]] for p in out["projects"]}
        self.assertEqual(found, {"bake-shop": [("Plain code (no AI)", "done")], working.NONE: [("Codex", "ask")]})

    def test_the_ai_list_has_no_pay_per_message_service_and_every_entry_has_a_job_type(self):
        from dsm import caps
        for entry in providers.CLOUD:
            self.assertIn(entry["cap"], caps.CAPS)
            self.assertTrue(caps.CAPS[entry["cap"]]["approval"])
            self.assertIn(entry["cost"], ("free", "plan"))


if __name__ == "__main__":
    unittest.main()
