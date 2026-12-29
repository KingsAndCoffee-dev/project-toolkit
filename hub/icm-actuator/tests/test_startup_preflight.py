from __future__ import annotations

import unittest
from pathlib import Path

from icm_actuator.startup import PLIST_LABEL, build_launch_agent_dict, run_startup_preflight

ROOT = Path(__file__).resolve().parent.parent


class TestStartupAndDaemon(unittest.TestCase):
    def test_launch_agent_plist_dict_has_valid_args(self) -> None:
        d = build_launch_agent_dict(
            "/opt/homebrew/bin/llama-server",
            ROOT / "models" / "qwen2.5-0.5b-instruct-q4_k_m.gguf",
            port=9931,
        )
        self.assertEqual(d["Label"], PLIST_LABEL)
        self.assertTrue(d["RunAtLoad"])
        self.assertTrue(d["KeepAlive"])
        self.assertIn("--port", d["ProgramArguments"])
        self.assertIn("9931", d["ProgramArguments"])

    def test_preflight_checks_cartridges_and_handles_missing_server_cleanly(self) -> None:
        res = run_startup_preflight(
            project_root=ROOT,
            cartridges_dir=ROOT / "cartridges",
            model_path=ROOT / "models" / "qwen2.5-0.5b-instruct-q4_k_m.gguf",
            server_url="http://127.0.0.1:19998",  # unreachable test port
            trigger_os_prompts=False,
        )
        self.assertEqual(res["status"], "warn")
        by_name = {c["name"]: c for c in res["checks"]}
        self.assertTrue(by_name["cartridges_read"]["ok"])
        self.assertFalse(by_name["warm_server"]["ok"])


if __name__ == "__main__":
    unittest.main()
