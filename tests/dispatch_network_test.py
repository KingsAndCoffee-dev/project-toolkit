"""Tests for ai-dispatch run --network and AI_DISPATCH_STATE_DIR."""
import os
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import orchestrator as orch  # noqa: E402


def run_args(**kw):
    base = dict(prompt=["fetch a public page"], lane="net-test", role="build", ai="codex",
                readonly=False, sensitive=False, fallback=False, network=False)
    base.update(kw)
    return Namespace(**base)


class NetworkCommandTests(unittest.TestCase):
    def test_codex_default_has_no_network(self):
        cmd = orch._build_worker_cmd("codex", "hello", False)
        self.assertEqual(cmd, ["codex", "exec", "--sandbox", "workspace-write", "hello"])

    def test_codex_network_keeps_workspace_write(self):
        cmd = orch._build_worker_cmd("codex", "hello", False, True)
        self.assertEqual(cmd, ["codex", "exec", "--sandbox", "workspace-write", "-c",
                               "sandbox_workspace_write.network_access=true", "hello"])
        self.assertNotIn("danger-full-access", cmd)
        self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", cmd)

    def test_other_workers_unchanged_by_network(self):
        for ai in ("claude", "agy", "gemini", "grok"):
            for readonly in (False, True):
                self.assertEqual(orch._build_worker_cmd(ai, "hello", readonly),
                                 orch._build_worker_cmd(ai, "hello", readonly, True))


class NetworkRunTests(unittest.TestCase):
    def run_dispatch(self, args):
        with (
            patch.object(orch.usage_radar, "collect_snapshot", return_value={"providers": {}}),
            patch.object(orch.usage_radar, "record_dispatch"),
            patch.object(orch, "_inject_lessons", side_effect=lambda prompt, cwd: prompt),
            patch.object(orch, "load_orch", return_value={}),
            patch.object(orch, "save_orch"),
            patch.object(orch, "_record_outcome"),
            patch.object(orch, "workers", return_value=["codex"]),
            patch.object(orch.subprocess, "run") as worker,
            patch("sys.stdout"),
        ):
            worker.return_value.returncode = 0
            worker.return_value.stdout = worker.return_value.stderr = ""
            code = orch.cmd_run(args)
            cmd = worker.call_args.args[0] if worker.call_args else None
        return code, cmd

    def test_codex_network_run(self):
        code, cmd = self.run_dispatch(run_args(network=True))
        self.assertEqual(code, 0)
        self.assertEqual(cmd[:4], ["codex", "exec", "--sandbox", "workspace-write"])
        self.assertIn("sandbox_workspace_write.network_access=true", cmd)

    def test_codex_default_run_stays_offline(self):
        code, cmd = self.run_dispatch(run_args())
        self.assertEqual(code, 0)
        self.assertNotIn("sandbox_workspace_write.network_access=true", cmd)

    def test_codex_readonly_network_refused(self):
        code, cmd = self.run_dispatch(run_args(network=True, readonly=True))
        self.assertEqual(code, 1)
        self.assertIsNone(cmd)

    def test_codex_research_network_refused(self):
        code, cmd = self.run_dispatch(run_args(network=True, role="research"))
        self.assertEqual(code, 1)
        self.assertIsNone(cmd)

    def test_missing_network_attribute_defaults_off(self):
        args = run_args()
        del args.network
        code, cmd = self.run_dispatch(args)
        self.assertEqual(code, 0)
        self.assertNotIn("sandbox_workspace_write.network_access=true", cmd)


class StateDirTests(unittest.TestCase):
    def test_state_dir_override_is_only_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"AI_DISPATCH_STATE_DIR": tmp}):
                paths = orch._state_paths(Path.cwd())
            self.assertEqual(paths, [Path(tmp) / "orchestrator.json"])
            self.assertNotIn(orch.GLOBAL_ORCH, paths)

    def test_default_paths_unchanged(self):
        env = dict(os.environ)
        env.pop("AI_DISPATCH_STATE_DIR", None)
        with patch.dict(os.environ, env, clear=True):
            paths = orch._state_paths(Path.cwd())
        self.assertEqual(paths[0], orch.GLOBAL_ORCH)

    def test_save_writes_only_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"AI_DISPATCH_STATE_DIR": tmp}):
                orch.save_orch(Path.cwd(), {"lanes": {}})
            self.assertTrue((Path(tmp) / "orchestrator.json").is_file())


if __name__ == "__main__":
    unittest.main()
