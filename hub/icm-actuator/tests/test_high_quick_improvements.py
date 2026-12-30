from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from icm_actuator.cache import clear_memory_cache, get_cached_result, store_cached_result
from icm_actuator.cartridges import expand_synonyms, load_cartridges, route_cartridges
from icm_actuator.cli import main as cli_main
from icm_actuator.executors import check_staged_warnings, execute_cartridge, summarize_toolkit_output
from icm_actuator.fastpath import match_tier0_fastpath
from icm_actuator.runner import run_batch, run_task, split_batch_tasks
from icm_actuator.safety import evaluate_safety, resolve_safe_path
from icm_actuator.telemetry import collect_stats, format_stats_summary

ROOT = Path(__file__).resolve().parent.parent
CARTRIDGES_DIR = ROOT / "cartridges"
MCP_SERVER_PATH = Path("~/Downloads/project-toolkit-main/tools/mcp_server.py").expanduser()


def _init_temp_git_repo(repo: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=str(repo), check=True)
    (repo / "hello.txt").write_text("v1\n", encoding="utf-8")
    subprocess.run(["git", "add", "hello.txt"], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(repo), check=True)


class TestHighQuickImprovements(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = load_cartridges(CARTRIDGES_DIR)
        clear_memory_cache()

    # #1 Tier 0 exact fast path skips nano model
    def test_01_tier0_fastpath_skips_model(self) -> None:
        act = match_tier0_fastpath("git status", self.reg)
        self.assertIsNotNone(act)
        self.assertEqual(act["tool"], "git_status")
        self.assertEqual(act["args"]["mode"], "status")

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            with mock.patch("icm_actuator.runner.infer_action", side_effect=AssertionError("Model should not be called")):
                rep = run_task(
                    task=f"list files in '{CARTRIDGES_DIR}'",
                    cartridges_dir=CARTRIDGES_DIR,
                    data_dir=data_dir,
                    backend="cascade",
                    use_cache=False,
                )
            self.assertEqual(rep.status, "pass")
            self.assertEqual(rep.backend, "tier0-fastpath")
            self.assertEqual(rep.latency_ms, 0)

    # #3 Synonym aliases map everyday phrasing to canonical tools
    def test_03_synonym_aliases(self) -> None:
        expanded = expand_synonyms("whats changed in this repo")
        self.assertIn("git", expanded)
        routed = [c.name for c, _ in route_cartridges("whats changed", self.reg, top_k=3)]
        self.assertEqual(routed[0], "git_status")

        routed_gate = [c.name for c, _ in route_cartridges("run fast gate", self.reg, top_k=3)]
        self.assertIn("gate_fast", routed_gate)

    # #7 Batch route splits tasks on newlines
    def test_07_batch_splits_on_newlines(self) -> None:
        lines = split_batch_tasks("# comment\n\ngit status\nlist files in .\n")
        self.assertEqual(lines, ["git status", "list files in ."])

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            (tmp_path / "a.txt").write_text("alpha\n", encoding="utf-8")
            tasks = f"list files in '{tmp_path}'\nread '{tmp_path / 'a.txt'}'"
            batch = run_batch(
                tasks_text=tasks,
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=tmp_path / "data",
                backend="heuristic",
            )
            self.assertEqual(batch.status, "pass")
            self.assertEqual(batch.count, 2)
            self.assertEqual(batch.passed, 2)
            self.assertIn("alpha", batch.results[1]["report"]["output"])

    # #12 Read-only result cache keyed by file mtime
    def test_12_readonly_cache_keyed_by_mtime(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            f = tmp_path / "sample.txt"
            f.write_text("version 1\n", encoding="utf-8")
            data_dir = tmp_path / "data"

            rep1 = run_task(
                task=f"read '{f}'",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=data_dir,
                backend="heuristic",
                use_cache=True,
            )
            self.assertEqual(rep1.status, "pass")
            self.assertEqual(rep1.output, "version 1")
            self.assertFalse(rep1.extra.get("cache_hit", False))

            rep2 = run_task(
                task=f"read '{f}'",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=data_dir,
                backend="heuristic",
                use_cache=True,
            )
            self.assertTrue(rep2.extra.get("cache_hit", False))
            self.assertEqual(rep2.output, "version 1")

            # Mutate file + bump mtime -> must invalidate cache
            f.write_text("version 2\n", encoding="utf-8")
            st = f.stat()
            os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
            rep3 = run_task(
                task=f"read '{f}'",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=data_dir,
                backend="heuristic",
                use_cache=True,
            )
            self.assertFalse(rep3.extra.get("cache_hit", False))
            self.assertEqual(rep3.output, "version 2")

    # #23 & #82 Block secret-looking file reads in file_read and head/tail/cat shell reads
    def test_23_and_82_block_secret_reads_via_file_read_head_tail_cat(self) -> None:
        shell_cart = self.reg["shell_run"]
        read_cart = self.reg["file_read"]

        for cmd in (
            "head -n 10 .env",
            "tail -n 5 ~/freqtrade/CREDENTIALS.txt",
            "cat ~/.ssh/id_rsa",
            "head -n 5 /app/secrets.json",
            "tail -n 5 /app/private.pem",
            "cat /app/service-account-prod.json",
        ):
            dec = evaluate_safety(shell_cart, {"command": cmd}, approved=True)
            self.assertEqual(dec.verdict, "deny", f"Expected deny for shell cmd: {cmd}")

        for path in (".env", ".env.local", "secrets.yaml", "server.key", "token.json", "~/freqtrade/CREDENTIALS.txt"):
            dec = evaluate_safety(read_cart, {"path": path}, approved=True)
            self.assertEqual(dec.verdict, "deny", f"Expected deny for file_read path: {path}")

        # .env.example template must remain allowed
        dec_ok = evaluate_safety(read_cart, {"path": ".env.example"}, approved=False)
        self.assertEqual(dec_ok.verdict, "allow")

    # #24 Resolve symlinks and '..' before path safety checks
    def test_24_resolve_symlinks_and_dotdot_before_safety(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            secret = tmp_path / ".env"
            secret.write_text("SECRET=123\n", encoding="utf-8")
            sub = tmp_path / "subdir"
            sub.mkdir()
            link = tmp_path / "harmless.txt"
            try:
                link.symlink_to(secret)
            except OSError:
                self.skipTest("this Windows account may not create symlinks")

            # Symlink to .env blocked in file_read and in head/tail/cat
            self.assertEqual(evaluate_safety(self.reg["file_read"], {"path": str(link)}, approved=True).verdict, "deny")
            self.assertEqual(evaluate_safety(self.reg["shell_run"], {"command": f"head -n 5 {link}"}, approved=True).verdict, "deny")
            self.assertEqual(evaluate_safety(self.reg["shell_run"], {"command": f"tail -n 5 {link}"}, approved=True).verdict, "deny")
            self.assertEqual(evaluate_safety(self.reg["shell_run"], {"command": f"cat {link}"}, approved=True).verdict, "deny")

            # '..' traversal to .env blocked
            traversal = str(sub / ".." / ".env")
            self.assertEqual(evaluate_safety(self.reg["file_read"], {"path": traversal}, approved=True).verdict, "deny")
            self.assertEqual(evaluate_safety(self.reg["shell_run"], {"command": f"head -n 5 {traversal}"}, approved=True).verdict, "deny")

            # Defense-in-depth in executor itself
            exec_res = execute_cartridge(self.reg["file_read"], {"path": str(link)})
            self.assertFalse(exec_res.ok)
            self.assertIn("Blocked", exec_res.error)

    # #31 gate.py --fast cartridge exists and is safe
    def test_31_gate_fast_cartridge(self) -> None:
        self.assertIn("gate_fast", self.reg)
        cart = self.reg["gate_fast"]
        self.assertEqual(cart.risk, "safe")
        self.assertIn("--fast", cart.command_template or [])

    # #34 Summarize toolkit output to pass/fail + failing lines
    def test_34_summarize_toolkit_output(self) -> None:
        noisy = "\n".join([f"check line {i} ok" for i in range(25)] + ["Status: fail: 2 checks failed", "FAIL: tree_check stray file"])
        summary = summarize_toolkit_output(noisy, "", exit_code=1)
        self.assertTrue(summary.startswith("FAIL (exit 1)"))
        self.assertIn("Status: fail", summary)
        self.assertIn("FAIL: tree_check stray file", summary)
        self.assertLess(len(summary.splitlines()), 10)

    # #41 & #46 Git diff --name-only, untracked listing, and staged graphify-out/.env warnings
    def test_41_and_46_git_diff_names_untracked_and_staged_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_temp_git_repo(repo)
            (repo / "hello.txt").write_text("v2\n", encoding="utf-8")
            (repo / "brand_new.txt").write_text("new\n", encoding="utf-8")

            res_diff = execute_cartridge(self.reg["git_status"], {"repo_path": str(repo), "mode": "diff_names"})
            self.assertTrue(res_diff.ok)
            self.assertIn("hello.txt", res_diff.output)

            res_untracked = execute_cartridge(self.reg["git_status"], {"repo_path": str(repo), "mode": "untracked"})
            self.assertTrue(res_untracked.ok)
            self.assertIn("brand_new.txt", res_untracked.output)

            # Stage graphify-out and .env -> must warn
            (repo / "graphify-out").mkdir()
            (repo / "graphify-out" / "graph.json").write_text("{}", encoding="utf-8")
            (repo / ".env").write_text("API_KEY=secret\n", encoding="utf-8")
            subprocess.run(["git", "add", "-f", "graphify-out/graph.json", ".env"], cwd=str(repo), check=True)

            warnings = check_staged_warnings(repo)
            self.assertEqual(len(warnings), 2)
            res_status = execute_cartridge(self.reg["git_status"], {"repo_path": str(repo), "mode": "status"})
            self.assertIn("WARNING:", res_status.output)
            self.assertIn("graphify-out/graph.json", res_status.output)
            self.assertIn(".env", res_status.output)

    # #51, #61, #62, #64, #68 Caller tracking, soak separation, stats aggregation & CLI
    def test_51_61_62_64_68_telemetry_caller_soak_separation_and_stats(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            # 1. Agent call with caller="grok"
            run_task(
                task=f"list files in '{CARTRIDGES_DIR}'",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=data_dir,
                backend="heuristic",
                caller="grok",
                source="agent",
                use_cache=False,
            )
            # 2. Agent escalation with caller="claude"
            run_task(
                task="book a flight to paris tomorrow",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=data_dir,
                backend="heuristic",
                caller="claude",
                source="agent",
            )
            # 3. Soak call -> separated into flywheel/soak/
            run_task(
                task=f"list files in '{CARTRIDGES_DIR}'",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=data_dir,
                backend="heuristic",
                caller="soak",
                source="soak",
                use_cache=False,
            )
            self.assertTrue((data_dir / "flywheel" / "soak" / "successes.jsonl").exists())

            agent_stats = collect_stats(data_dir, include_soak=False)
            self.assertEqual(agent_stats["total_calls"], 2)
            self.assertEqual(agent_stats["success_count"], 1)
            self.assertEqual(agent_stats["escalation_count"], 1)
            self.assertEqual(agent_stats["escalation_rate_pct"], 50.0)
            self.assertEqual(agent_stats["by_caller"].get("grok"), 1)
            self.assertEqual(agent_stats["by_caller"].get("claude"), 1)
            self.assertEqual(agent_stats["by_tool"].get("file_list"), 1)
            self.assertEqual(agent_stats["top_escalated_phrasings"][0]["task"], "book a flight to paris tomorrow")

            all_stats = collect_stats(data_dir, include_soak=True)
            self.assertEqual(all_stats["total_calls"], 3)

            # CLI stats command
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli_main(["--data-dir", str(data_dir), "stats"])
            self.assertEqual(rc, 0)
            self.assertIn("ICM Actuator Stats", buf.getvalue())
            self.assertIn("grok=1", buf.getvalue())

    # #71 & #74 CLI --brief and --cwd
    def test_71_and_74_cli_brief_and_cwd(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            (tmp_path / "marker_cwd_file.txt").write_text("ok\n", encoding="utf-8")
            data_dir = tmp_path / "data"

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli_main([
                    "--cartridges-dir", str(CARTRIDGES_DIR),
                    "--data-dir", str(data_dir),
                    "run", "list files",
                    "--cwd", str(tmp_path),
                    "--caller", "grok",
                    "--brief",
                ])
            self.assertEqual(rc, 0)
            out = buf.getvalue()
            self.assertTrue(out.startswith("Status: pass"))
            self.assertIn("marker_cwd_file.txt", out)
            self.assertNotIn("Action:", out)

    # #81 Every writing cartridge must be confirm risk
    def test_81_every_writing_cartridge_is_confirm_risk(self) -> None:
        writing_executors = {"file_write", "icm_check", "macos_open", "macos_shortcut", "shell", "http"}
        must_be_confirm_names = {"icm_check_writer", "graphify_refresh", "file_write", "shell_run", "soak_bench"}
        for name, cart in self.reg.items():
            if cart.executor in writing_executors or name in must_be_confirm_names:
                self.assertEqual(cart.risk, "confirm", f"Writing/mutating cartridge '{name}' must be risk='confirm'")

    # #88 MCP toolkit_actuator never passes --approve
    def test_88_mcp_never_passes_approve(self) -> None:
        if not MCP_SERVER_PATH.exists():
            self.skipTest(f"MCP server not found at {MCP_SERVER_PATH}")
        src = MCP_SERVER_PATH.read_text(encoding="utf-8")
        # Locate toolkit_actuator handler block
        idx = src.find('if name == "toolkit_actuator":')
        self.assertGreater(idx, 0, "toolkit_actuator handler missing from mcp_server.py")
        handler_block = src[idx : idx + 1500]
        self.assertNotIn("--approve", handler_block, "MCP toolkit_actuator must NEVER pass --approve")

        # Also dynamically invoke run_tool with mocked subprocess.run
        tools_dir = str(MCP_SERVER_PATH.parent)
        added = False
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
            added = True
        try:
            import mcp_server  # type: ignore
            captured_cmds = []

            def fake_run(cmd, **kwargs):
                captured_cmds.append(list(cmd))
                return subprocess.CompletedProcess(cmd, 0, stdout='{"status":"pass"}', stderr="")

            with mock.patch.object(mcp_server.subprocess, "run", side_effect=fake_run):
                for i, act in enumerate(("route", "run", "batch", "loop"), 1):
                    mcp_server.handle(
                        {
                            "jsonrpc": "2.0",
                            "id": i,
                            "method": "tools/call",
                            "params": {
                                "name": "toolkit_actuator",
                                "arguments": {"action": act, "task": "git status", "approve": True},
                            },
                        },
                        ROOT,
                    )
            self.assertEqual(len(captured_cmds), 4)
            for cmd in captured_cmds:
                self.assertNotIn("--approve", cmd, f"MCP spawned command with --approve: {cmd}")
        finally:
            if added and tools_dir in sys.path:
                sys.path.remove(tools_dir)


if __name__ == "__main__":
    unittest.main()
