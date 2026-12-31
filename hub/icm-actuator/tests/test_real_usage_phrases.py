from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from icm_actuator.cartridges import load_cartridges, route_cartridges
from icm_actuator.fastpath import match_tier0_fastpath
from icm_actuator.runner import run_task

ROOT = Path(__file__).resolve().parent.parent
CARTRIDGES_DIR = ROOT / "cartridges"


class TestRealUsagePhrases(unittest.TestCase):
    """Data-driven test set grounded in real everyday agent/user phrasings (not synthetic soak prompts)."""

    def setUp(self) -> None:
        self.reg = load_cartridges(CARTRIDGES_DIR)

    def test_everyday_phrases_route_to_expected_cartridge(self) -> None:
        cases = [
            ("whats changed", "git_status"),
            ("what's changed in this repo", "git_status"),
            ("which branch am i on", "git_status"),
            ("show untracked files", "git_status"),
            ("git diff --name-only", "git_status"),
            ("recent commits", "git_status"),
            ("list files in ./cartridges", "file_list"),
            ("whats inside ./scripts", "file_list"),
            ("read file './AGENTS.md'", "file_read"),
            ("run fast gate", "gate_fast"),
            ("my todos", "ai_todo_read"),
            ("where is project example-project", "folder_map_lookup"),
        ]
        for phrase, expected_tool in cases:
            with self.subTest(phrase=phrase):
                routed = [c.name for c, _ in route_cartridges(phrase, self.reg, top_k=3)]
                self.assertTrue(routed, f"No cartridge routed for {phrase!r}")
                self.assertIn(expected_tool, routed[:2], f"Expected {expected_tool} in top-2 for {phrase!r}, got {routed}")

    def test_fastpath_phrases_skip_model(self) -> None:
        fast_cases = [
            ("whats changed", "git_status", "status"),
            ("git diff --name-only", "git_status", "diff_names"),
            ("untracked files", "git_status", "untracked"),
            ("current branch", "git_status", "branch"),
            ("recent commits", "git_status", "log"),
            ("list files in .", "file_list", None),
            ("gate.py --fast", "gate_fast", None),
            ("my todos", "ai_todo_read", None),
        ]
        for phrase, expected_tool, expected_mode in fast_cases:
            with self.subTest(phrase=phrase):
                act = match_tier0_fastpath(phrase, self.reg)
                self.assertIsNotNone(act, f"Expected Tier 0 fast path for {phrase!r}")
                self.assertEqual(act["tool"], expected_tool)
                if expected_mode is not None:
                    self.assertEqual(act["args"].get("mode"), expected_mode)

    def test_out_of_domain_phrases_escalate_at_tier0(self) -> None:
        ood_phrases = [
            "book a flight to miami next tuesday",
            "send an email to rachel about dinner",
            "check my bank balance",
            "order groceries from instacart",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            for phrase in ood_phrases:
                with self.subTest(phrase=phrase):
                    rep = run_task(
                        task=phrase,
                        cartridges_dir=CARTRIDGES_DIR,
                        data_dir=data_dir,
                        backend="heuristic",
                    )
                    self.assertEqual(rep.status, "escalated", f"Expected early escalation for {phrase!r}")
                    self.assertEqual(rep.backend, "tier0-gate")
                    self.assertEqual(rep.latency_ms, 0)


if __name__ == "__main__":
    unittest.main()
