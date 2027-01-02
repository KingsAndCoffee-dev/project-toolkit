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

    def test_shell_git_routes_to_local(self) -> None:
        res = ai_router.route_task("commit and push to github")
        self.assertEqual(res["tier"], "tier0-local")

    def test_public_monitoring_routes_to_grok_manual(self) -> None:
        res = ai_router.route_task("monitor public updates overnight")
        self.assertEqual(res["tier"], "grok-manual")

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
        self.assertEqual(grok_cmd[1:], ["-p", "hello", "--model", "grok-4.7", "--output-format", "text"])
        self.assertTrue(grok_cmd[0] == "cursor-agent" or grok_cmd[0].endswith("/cursor-agent"))
        self.assertNotIn("grok-build", grok_cmd[0])

    def test_grok_model_env_override(self) -> None:
        import os
        import orchestrator
        from unittest.mock import patch
        with patch.dict(os.environ, {"GROK_BUILD_MODEL": "custom-model"}):
            self.assertEqual(orchestrator._build_worker_cmd("grok", "hello", True)[4], "custom-model")

    def test_grok_cli_ready_detects_logged_out_and_missing(self) -> None:
        import orchestrator
        from unittest.mock import MagicMock, patch
        with patch.object(orchestrator.shutil, "which", return_value=None):
            self.assertFalse(orchestrator._grok_cli_ready()[0])
        logged_out = MagicMock(returncode=0, stdout="Not logged in\n", stderr="")
        with patch.object(orchestrator.shutil, "which", return_value="/x/cursor-agent"),                 patch.object(orchestrator.subprocess, "run", return_value=logged_out) as run:
            self.assertFalse(orchestrator._grok_cli_ready()[0])
            self.assertEqual(run.call_args[0][0], ["/x/cursor-agent", "status"])
        logged_in = MagicMock(returncode=0, stdout="Logged in\n", stderr="")
        with patch.object(orchestrator.shutil, "which", return_value="/x/cursor-agent"),                 patch.object(orchestrator.subprocess, "run", return_value=logged_in):
            self.assertTrue(orchestrator._grok_cli_ready()[0])


class BalanceTests(unittest.TestCase):
    def setUp(self):
        self.p = {k: dict(installed=True, status="ok", five_hour_used_pct=25,
                          weekly_used_pct=25) for k in ("agy", "codex", "claude", "gemini")}

    def choices(self, task, **kwargs):
        route = ai_router.route_task(task, **kwargs)
        return ai_router.workers(task, route, {"providers": self.p})

    def test_local(self):
        self.assertEqual(self.choices("rename one file"), ["local"])

    def test_limits(self):
        self.p["agy"]["weekly_used_pct"] = 85
        self.p["codex"]["five_hour_used_pct"] = 70
        self.assertEqual(self.choices("write unit tests"), ["claude"])
        self.p["claude"]["status"] = "cooldown"
        self.assertEqual(self.choices("write unit tests"), [])
        self.assertEqual(self.choices("research public libraries"), [])

    def test_plural_tests(self):
        self.assertEqual(self.choices("write unit tests")[0], "codex")

    def test_agy_checks_and_automation_are_specific(self):
        for task in ("automation", "scheduled automation", "automation job", "automation script run",
                     "run the automation script", "browser QA", "visual check", "multimodal review",
                     "compare screenshots", "check the video", "verify layout in the browser"):
            with self.subTest(task=task):
                self.assertIn("agy", self.choices(task))
        for task in ("automate builds", "automation helper", "multimodal parser", "test video decoder",
                     "test the new video renderer", "refactor browser checks", "fix scheduled automation",
                     "implement visual QA", "debug automation job", "add feature to compare screenshots"):
            with self.subTest(task=task):
                self.assertNotIn("agy", self.choices(task))

    def test_agy_research_and_large_context_take_priority_over_coding_words(self):
        self.assertIn("agy", self.choices("research how to update library X"))
        self.assertTrue(ai_router.agy_role("how to update library X", "research", 0))
        task = "update library X"
        self.assertIn("agy", self.choices(task, context_k=200))
        self.assertNotIn("agy", self.choices(task, context_k=199))
        self.assertNotIn("agy", self.choices(task, sensitive=True, context_k=200))
        self.assertNotIn("agy", self.choices("research how to update library X", sensitive=True))

    def test_agy_role_cannot_override_coding_intent(self):
        for role in ("automation", "browser", "multimodal", "visual-qa"):
            for task in ("refactor module", "fix parsing", "implement a parser", "debug script", "add feature"):
                with self.subTest(role=role, task=task):
                    route = ai_router.route_task(task, task_type=role)
                    choices = ai_router.workers(task, route, {"providers": self.p}, role)
                    self.assertNotIn("agy", choices)
        self.assertTrue(ai_router.agy_role("run the daily job", "automation", 0))
        for role in ("browser", "multimodal", "visual-qa"):
            self.assertFalse(ai_router.agy_role("test the video pipeline", role, 0))
            self.assertTrue(ai_router.agy_role("inspect the layout", role, 0))

    def test_shift_before_limit(self):
        self.assertEqual(self.choices("unit test")[0], "codex")
        self.p["codex"]["recent_jobs"] = 3
        self.assertEqual(self.choices("unit test")[0], "claude")
        self.p["codex"].update(recent_jobs=0, five_hour_used_pct=65)
        self.assertEqual(self.choices("unit test")[0], "claude")

    def test_private(self):
        for text in ("research customer invoices", "research my mail", "research benefits"):
            self.assertTrue(set(self.choices(text)) <= {"claude", "codex"})
            self.assertEqual(self.choices(text, single_ai="gemini"), ["local"])

    def test_grok_manual(self):
        self.assertEqual(self.choices("monitor public updates"), [])

    def test_no_image_fallback(self):
        self.p["codex"]["status"] = "error"
        self.assertEqual(self.choices("image batch"), [])

    def test_shared_google_budget(self):
        self.assertEqual(self.choices("research web standards")[0], "agy")
        self.p["agy"]["status"] = "throttled"
        self.assertNotIn("agy", self.choices("research web standards"))
        self.assertNotIn("gemini", self.choices("research web standards"))
        self.p["codex"]["status"] = "warn"
        self.assertIn("codex", self.choices("unit test"))
    def test_chair(self):
        import usage_radar as radar
        snap = {"providers": self.p}
        self.assertEqual(radar.pick_chair(snap)["chair"], "agy")
        self.p["agy"]["weekly_used_pct"] = 90.1
        self.p["codex"]["five_hour_used_pct"] = 79
        self.assertEqual(radar.pick_chair(snap)["chair"], "claude")

    def test_busy_workers_still_rotate(self):
        self.p["codex"]["recent_jobs"] = 12
        self.p["claude"]["recent_jobs"] = 4
        self.assertEqual(self.choices("unit test", sensitive=True)[0], "claude")

    def test_google_reserve(self):
        self.p["agy"].update(provider="agy", weekly_used_pct=55)
        self.p["claude"]["weekly_used_pct"] = 55
        self.p["codex"]["weekly_used_pct"] = 55
        self.assertEqual(self.choices("research public libraries")[0], "claude")

    def test_grok_gate(self):
        import orchestrator as orch
        from argparse import Namespace
        from unittest.mock import patch
        args = Namespace(prompt=["monitor public updates"], role="research",
                         ai="auto", sensitive=False)
        self.p["grok"] = dict(installed=True, status="stale")
        with (
            patch.object(orch.usage_radar, "collect_snapshot", return_value={"providers": self.p}),
            patch.object(orch, "_inject_lessons", return_value="monitor public updates"),
            patch.object(orch, "_grok_cli_ready") as ready,
        ):
            self.assertEqual(orch.cmd_run(args), 1)
            ready.assert_not_called()

    def test_research_command(self):
        import orchestrator as orch
        from argparse import Namespace
        from unittest.mock import patch
        args = Namespace(prompt=["research public libraries"], role="research",
                         ai="auto", readonly=False, sensitive=False, fallback=False, lane="test")
        with (
            patch.object(orch.usage_radar, "collect_snapshot", return_value={"providers": self.p}),
            patch.object(orch.usage_radar, "record_dispatch"),
            patch.object(orch, "_inject_lessons", return_value="unrelated context"),
            patch.object(orch, "load_orch", return_value={}),
            patch.object(orch, "save_orch"),
            patch.object(orch, "_record_outcome"),
            patch.object(orch.subprocess, "run") as worker,
        ):
            worker.return_value.returncode = 0
            worker.return_value.stdout = worker.return_value.stderr = ""
            self.assertEqual(orch.cmd_run(args), 0)
            cmd = worker.call_args.args[0]
            self.assertEqual(cmd[0], "agy")
            self.assertIn("gemini-4-neon-low", cmd)
            self.assertIn("plan", cmd)
            self.assertNotIn("unrelated context", cmd[2])
            self.assertNotIn("GEMINI_API_KEY", worker.call_args.kwargs["env"])
            worker.reset_mock()
            worker.return_value.returncode = 1
            self.assertEqual(orch.cmd_run(args), 1)
            self.assertEqual(worker.call_count, 3)

    def test_audit_routing_guards_and_effort(self) -> None:
        import orchestrator as orch
        # Codex terminal/WebDev routing under 200K vs >=200K cliff redirect to Gemini
        codex_route = ai_router.route_task("fix terminal cli execution and webdev button")
        self.assertEqual(codex_route["tier"], "tier3-codex")
        self.assertEqual(codex_route["effort"], "medium")
        long_route = ai_router.route_task("terminal benchmark across 280k tokens context", context_k=280)
        self.assertEqual(long_route["tier"], "tier1-gemini")
        self.assertNotIn("codex", ai_router.workers("terminal benchmark", long_route, {"providers": self.p}))

        # Opus effort: High by default on refactor, Max only on high risk
        med_claude = ai_router.route_task("refactor auth module")
        self.assertEqual(med_claude["tier"], "tier2-claude")
        self.assertEqual(med_claude["effort"], "high")
        max_claude = ai_router.route_task("refactor auth module", risk="high")
        self.assertEqual(max_claude["effort"], "max")

        # Grok blocks >=200K and coding/auth/high-risk
        self.assertNotEqual(ai_router.route_task("monitor public repo 250k context")["tier"], "grok-manual")
        self.assertNotEqual(ai_router.route_task("grok refactor auth credential flow")["tier"], "grok-manual")

        # Claude worker command defaults to sonnet/medium or opus/high without forcing max
        cmd_med = orch._build_worker_cmd("claude", "hello", True, effort="medium", model="sonnet")
        self.assertIn("--model", cmd_med)
        self.assertIn("sonnet", cmd_med)
        self.assertIn("medium", cmd_med)


if __name__ == "__main__":
    unittest.main()
