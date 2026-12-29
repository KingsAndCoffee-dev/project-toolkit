from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from icm_actuator.cartridges import expand_synonyms, load_cartridges
from icm_actuator.cli import main as cli_main
from icm_actuator.executors import check_commit_scope, execute_cartridge
from icm_actuator.flywheel import log_flywheel_record
from icm_actuator.runner import run_task
from icm_actuator.safety import REDACTED_MARKER, redact_secrets
from icm_actuator.startup import build_launch_agent_dict
from icm_actuator.telemetry import (
    collect_stats,
    estimate_tokens_saved,
    format_sarge_summary,
    learn_routing_keywords,
    save_learned_synonyms,
)

ROOT = Path(__file__).resolve().parent.parent
CARTRIDGES_DIR = ROOT / "cartridges"
MCP_SERVER_PATH = Path("~/Downloads/project-toolkit-main/tools/mcp_server.py").expanduser()


def _init_repo(repo: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=str(repo), check=True)
    (repo / "keep.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "keep.py"], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(repo), check=True)


class TestEightImprovements(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = load_cartridges(CARTRIDGES_DIR)

    # #4 Learn routing keywords from flywheel escalations
    def test_04_learn_routing_keywords_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            for task in (
                "inspect branch divergence",
                "inspect branch divergence",
                "inspect branch divergence",
                "order pizza online",
                "order pizza online",
            ):
                log_flywheel_record(
                    data_dir, "escalations", task, [], {"tool": "escalate", "args": {}},
                    "escalated", "out_of_domain", "tier0-gate", caller="claude", source="agent",
                )
            rep = learn_routing_keywords(data_dir, CARTRIDGES_DIR, min_count=2)
            self.assertEqual(rep["escalations_scanned"], 5)
            phrases = {item["phrase"]: item["suggested_cartridge"] for item in rep["candidate_phrases"]}
            self.assertEqual(phrases.get("branch divergence"), "git_status")
            self.assertEqual(phrases.get("order pizza"), "out_of_domain")

            # Save learned synonyms and confirm expand_synonyms picks them up
            saved_path = save_learned_synonyms(data_dir, {"branch divergence": "git_status branch"})
            self.assertTrue(saved_path.exists())
            expanded = expand_synonyms("check branch divergence", extra_aliases={"branch divergence": "git_status branch"})
            self.assertIn("git_status", expanded)

            # CLI learn-routes works cleanly
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli_main(["--cartridges-dir", str(CARTRIDGES_DIR), "--data-dir", str(data_dir), "learn-routes", "--json"])
            self.assertEqual(rc, 0)
            parsed = json.loads(buf.getvalue())
            self.assertEqual(parsed["escalations_scanned"], 5)

    # #11 llama-server prompt caching + --cache-reuse flags
    def test_11_launch_agent_includes_cache_flags(self) -> None:
        plist = build_launch_agent_dict("/opt/homebrew/bin/llama-server", Path("/tmp/model.gguf"))
        argv = plist["ProgramArguments"]
        self.assertIn("--cache-prompt", argv)
        self.assertIn("--cache-reuse", argv)
        idx = argv.index("--cache-reuse")
        self.assertEqual(argv[idx + 1], "256")

    # #28 Redact key-like strings from all tool output
    def test_28_redact_secrets_in_text_and_executor_output(self) -> None:
        sample = "\n".join([
            "openai=sk-proj-abc1234567890xyz987654321",
            "google=AIzaSyDummyKeyValue1234567890abcdef",
            "github=ghp_1234567890abcdefghij1234567890",
            "slack=xoxb-1234567890-abcdefghij",
            "aws=AKIAIOSFODNN7EXAMPLE",
            "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.payload.sig",
            "MY_API_KEY=supersecretvalue123",
            "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA\n-----END RSA PRIVATE KEY-----",
            "normal_line=hello_world",
        ])
        cleaned = redact_secrets(sample)
        for leak in (
            "sk-proj-abc1234567890",
            "AIzaSyDummyKeyValue",
            "ghp_1234567890",
            "xoxb-1234567890",
            "AKIAIOSFODNN7EXAMPLE",
            "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9",
            "supersecretvalue123",
            "MIIEowIBAAKCAQEA",
        ):
            self.assertNotIn(leak, cleaned, f"Secret leaked after redaction: {leak}")
        self.assertIn(REDACTED_MARKER, cleaned)
        self.assertIn("normal_line=hello_world", cleaned)

        # End-to-end through file_read executor on a non-secret-named notes file containing a key
        with tempfile.TemporaryDirectory() as tmp:
            notes = Path(tmp) / "notes.txt"
            notes.write_text("note: ghp_1234567890abcdefghij1234567890\n", encoding="utf-8")
            res = execute_cartridge(self.reg["file_read"], {"path": str(notes)})
            self.assertTrue(res.ok)
            self.assertNotIn("ghp_1234567890", res.output)
            self.assertIn(REDACTED_MARKER, res.output)

    # #39 MCP toolkit_actuator batch action (with cwd, brief, caller, and NEVER --approve)
    def test_39_mcp_toolkit_actuator_batch_action(self) -> None:
        if not MCP_SERVER_PATH.exists():
            self.skipTest(f"MCP server not found at {MCP_SERVER_PATH}")
        tools_dir = str(MCP_SERVER_PATH.parent)
        added = False
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
            added = True
        try:
            import mcp_server  # type: ignore
            captured = []

            def fake_run(cmd, **kwargs):
                captured.append(list(cmd))
                return subprocess.CompletedProcess(cmd, 0, stdout="[pass] git branch\nmain", stderr="")

            with mock.patch.object(mcp_server.subprocess, "run", side_effect=fake_run):
                resp = mcp_server.handle(
                    {
                        "jsonrpc": "2.0",
                        "id": 42,
                        "method": "tools/call",
                        "params": {
                            "name": "toolkit_actuator",
                            "arguments": {
                                "action": "batch",
                                "task": "git branch\nlist files in .",
                                "cwd": str(ROOT),
                                "brief": True,
                                "caller": "claude",
                                "approve": True,
                            },
                        },
                    },
                    ROOT,
                )
            self.assertIsNotNone(resp)
            self.assertEqual(len(captured), 1)
            cmd = captured[0]
            self.assertIn("batch", cmd)
            self.assertIn("--brief", cmd)
            self.assertIn("--cwd", cmd)
            self.assertIn("--caller", cmd)
            self.assertIn("claude", cmd)
            self.assertNotIn("--approve", cmd)
        finally:
            if added and tools_dir in sys.path:
                sys.path.remove(tools_dir)

    # #42 Git commit_scope check flags out-of-scope dirty/staged files
    def test_42_git_commit_scope_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_repo(repo)
            (repo / "keep.py").write_text("x = 2\n", encoding="utf-8")
            (repo / "stray.txt").write_text("oops\n", encoding="utf-8")

            bad = execute_cartridge(
                self.reg["git_status"],
                {"repo_path": str(repo), "mode": "commit_scope", "expected_files": "keep.py"},
            )
            self.assertFalse(bad.ok)
            self.assertIn("OUT_OF_SCOPE: stray.txt", bad.output)
            self.assertIn("IN_SCOPE (1): keep.py", bad.output)

            good = check_commit_scope(repo, "keep.py, stray.txt")
            self.assertTrue(good.ok)
            self.assertNotIn("OUT_OF_SCOPE", good.output)

    # #55 & #63 Sarge per-AI summary and estimated cloud tokens saved
    def test_55_and_63_sarge_per_ai_summary_and_token_savings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            run_task(
                task=f"list files in '{CARTRIDGES_DIR}'",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=data_dir,
                backend="heuristic",
                caller="grok",
                use_cache=True,
            )
            # Second identical call -> cache hit
            run_task(
                task=f"list files in '{CARTRIDGES_DIR}'",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=data_dir,
                backend="heuristic",
                caller="grok",
                use_cache=True,
            )
            # Escalation by gemini
            run_task(
                task="book a hotel room in tampa",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=data_dir,
                backend="heuristic",
                caller="gemini",
            )

            stats = collect_stats(data_dir)
            self.assertGreater(stats["est_tokens_saved_total"], 0)
            self.assertEqual(stats["per_caller"]["grok"]["passed"], 2)
            self.assertEqual(stats["per_caller"]["grok"]["cache_hits"], 1)
            self.assertGreater(stats["per_caller"]["grok"]["est_tokens_saved"], 0)
            self.assertEqual(stats["per_caller"]["gemini"]["escalated"], 1)
            self.assertEqual(stats["per_caller"]["gemini"]["est_tokens_saved"], 0)
            self.assertEqual(estimate_tokens_saved("escalate"), 0)

            sarge_txt = format_sarge_summary(stats)
            self.assertIn("Sarge Per-AI Summary", sarge_txt)
            self.assertIn("grok", sarge_txt)
            self.assertIn("gemini", sarge_txt)

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli_main(["--data-dir", str(data_dir), "stats", "--sarge"])
            self.assertEqual(rc, 0)
            self.assertIn("Sarge Per-AI Summary", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
