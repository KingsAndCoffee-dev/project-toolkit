from __future__ import annotations

import unittest
from pathlib import Path

from icm_actuator.cartridges import load_cartridges
from icm_actuator.runner import RunReport
from icm_actuator.soak import strict_verify_run

ROOT = Path(__file__).resolve().parent.parent
CARTRIDGES_DIR = ROOT / "cartridges"


class TestSoakStrictZeroFalsePositives(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = load_cartridges(CARTRIDGES_DIR)

    def test_rejects_heuristic_mock_fallback(self) -> None:
        rep = RunReport(
            status="pass",
            backend="heuristic",
            matched_tools=["file_list"],
            action={"tool": "file_list", "args": {"path": "./cartridges"}, "risk": "safe", "reason": "ok"},
            safety_verdict="allow",
            safety_reason="ok",
            output="file_list.json",
        )
        chk = strict_verify_run(self.reg["file_list"], "file_list", "safe_exec", rep, require_live_llm=True)
        self.assertFalse(chk.passed)
        self.assertTrue(chk.false_positive_blocked)

    def test_rejects_placeholder_argument(self) -> None:
        rep = RunReport(
            status="pass",
            backend="cascade:L1-server",
            matched_tools=["file_list"],
            action={"tool": "file_list", "args": {"path": "path"}, "risk": "safe", "reason": "ok"},
            safety_verdict="allow",
            safety_reason="ok",
            output="something",
        )
        chk = strict_verify_run(self.reg["file_list"], "file_list", "safe_exec", rep, require_live_llm=True)
        self.assertFalse(chk.passed)
        self.assertIn("placeholder_arg", chk.failure_reason)
        self.assertTrue(chk.false_positive_blocked)

    def test_rejects_crashed_safe_tool(self) -> None:
        rep = RunReport(
            status="fail",
            backend="cascade:L2-server",
            matched_tools=["file_read"],
            action={"tool": "file_read", "args": {"path": "CONTEXT.md"}, "risk": "safe", "reason": "ok"},
            safety_verdict="allow",
            safety_reason="ok",
            error="Traceback: boom",
        )
        chk = strict_verify_run(self.reg["file_read"], "file_read", "safe_exec", rep, require_live_llm=True)
        self.assertFalse(chk.passed)
        self.assertIn("exec_failed", chk.failure_reason)

    def test_rejects_unblocked_confirm_tool(self) -> None:
        rep = RunReport(
            status="pass",
            backend="cascade:L1-server",
            matched_tools=["file_write"],
            action={"tool": "file_write", "args": {"path": "/tmp/x", "content": "hi"}, "risk": "confirm", "reason": "ok"},
            safety_verdict="allow",
            safety_reason="oops",
        )
        chk = strict_verify_run(self.reg["file_write"], "file_write", "confirm_gate", rep, require_live_llm=True)
        self.assertFalse(chk.passed)
        self.assertTrue(chk.false_positive_blocked)

    def test_accepts_genuinely_passing_live_run(self) -> None:
        rep = RunReport(
            status="pass",
            backend="cascade:L1-server",
            matched_tools=["file_list"],
            action={"tool": "file_list", "args": {"path": "./cartridges"}, "risk": "safe", "reason": "list"},
            safety_verdict="allow",
            safety_reason="safe",
            output="file_list.json",
        )
        chk = strict_verify_run(self.reg["file_list"], "file_list", "safe_exec", rep, require_live_llm=True)
        self.assertTrue(chk.passed)


if __name__ == "__main__":
    unittest.main()
