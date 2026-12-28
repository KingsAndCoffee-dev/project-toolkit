"""Tests for ai_router.py and upgraded handoff_note.py."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import TOOLS, make_repo, run, write

sys.path.insert(0, str(TOOLS))
import ai_router


class AiRouterAndHandoffTests(unittest.TestCase):
    def test_tier0_local_for_checks(self) -> None:
        res = ai_router.route_task("check git status and run lint")
        self.assertEqual(res["tier"], "tier0-local")

    def test_tier1_gemini_for_video_and_ui(self) -> None:
        res = ai_router.route_task("analyze 20 min YouTube tutorial video")
        self.assertEqual(res["tier"], "tier1-gemini")

    def test_tier2_claude_for_refactor(self) -> None:
        res = ai_router.route_task("refactor auth across 5 files")
        self.assertEqual(res["tier"], "tier2-claude")

    def test_sensitive_blocks_free_gemini(self) -> None:
        res = ai_router.route_task("summarize YouTube video about my bank invoice", sensitive=True)
        self.assertNotEqual(res["tier"], "tier1-gemini")
        self.assertTrue(res["sensitive"])

    def test_llm_training_avoids_claude(self) -> None:
        res = ai_router.route_task("fine-tune abliterated llm gguf")
        self.assertNotEqual(res["tier"], "tier2-claude")
        self.assertNotEqual(res["reviewer"], "tier2-claude")

    def test_shell_git_routes_to_sarge_grok(self) -> None:
        res = ai_router.route_task("commit and push to github")
        self.assertEqual(res["tier"], "sarge-grok")

    def test_cross_model_review_never_self_reviews(self) -> None:
        for author in ("claude", "gemini", "codex"):
            res = ai_router.route_review(author)
            self.assertNotIn(author, str(res["tier"]))

    def test_compact_handoff_writes_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(Path(tmp) / "repo")
            write(repo, "a.py", "print(1)\n")
            out = repo / "_shared" / "handoff.md"
            done = run("handoff_note.py", "--root", str(repo), "--from", "gemini", "--to", "claude", "--next", "Run gate", "--compact", "--out", str(out), cwd=repo)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            text = out.read_text(encoding="utf-8")
            self.assertIn("gemini", text)
            self.assertIn("claude", text)
            self.assertIn("Run gate", text)

    def test_cli_json(self) -> None:
        done = run("ai_router.py", "--task", "run unit test suite", "--json", cwd=TOOLS.parent)
        self.assertEqual(done.returncode, 0)
        data = json.loads(done.stdout)
        self.assertEqual(data["tier"], "tier3-codex")
        self.assertEqual(data["topology"], "single")

    def test_dynamic_topology_scaling(self) -> None:
        local = ai_router.route_task("check git status")
        self.assertEqual(local["topology"], "local")
        simple = ai_router.route_task("write unit test", files=1, diff_lines=30, risk="low")
        self.assertEqual(simple["topology"], "single")
        dense = ai_router.route_task("refactor auth module", files=6, diff_lines=300, risk="high")
        self.assertEqual(dense["topology"], "parallel")

    def test_mcp_route_and_radar_tools(self) -> None:
        import mcp_server
        text, is_err = mcp_server.call("toolkit_route", {"task": "refactor auth", "files": 6, "risk": "high"}, TOOLS.parent)
        self.assertFalse(is_err, text)
        data = json.loads(text)
        self.assertEqual(data["topology"], "parallel")
        r_text, r_err = mcp_server.call("toolkit_radar", {"sensitive": True}, TOOLS.parent)
        self.assertFalse(r_err, r_text)
        r_data = json.loads(r_text)
        self.assertIn("recommended_chair", r_data)

    def test_dispatch_checks_lessons_before_gemini(self):
        import orchestrator as orch
        from unittest.mock import patch
        from argparse import Namespace
        args = Namespace(prompt=["review"], sensitive=False, ai="gemini", fallback=False)
        with (
            patch.object(orch, "_inject_lessons", return_value="review private payroll"),
            patch.object(orch.usage_radar, "collect_snapshot", return_value={}),
            patch.object(orch.usage_radar, "pick_chair", return_value={}),
            patch.object(orch, "load_orch", return_value={}),
            patch.object(orch.subprocess, "run") as worker,
        ):
            self.assertEqual(orch.cmd_run(args), 1)
            worker.assert_not_called()

    def test_orchestrator_worker_commands(self) -> None:
        import orchestrator
        g_cmd = orchestrator._build_worker_cmd("gemini", "hello", True)
        self.assertTrue(g_cmd[0].endswith("gemini-ask") or g_cmd[0] == "gemini")
        grok_cmd = orchestrator._build_worker_cmd("grok", "hello", True)
        self.assertIn("-p", grok_cmd)


if __name__ == "__main__":
    unittest.main()
