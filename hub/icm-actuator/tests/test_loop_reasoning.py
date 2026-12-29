from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from icm_actuator.loop import run_loop

ROOT = Path(__file__).resolve().parent.parent
CARTRIDGES_DIR = ROOT / "cartridges"


class TestLoopReasoning(unittest.TestCase):
    def test_single_step_loop_executes_then_completes_with_done(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rep = run_loop(
                task=f"list files in '{CARTRIDGES_DIR}'",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=Path(tmp) / "data",
                max_steps=4,
                backend="heuristic",
            )
            self.assertEqual(rep.status, "pass")
            self.assertEqual(rep.steps_taken, 2)
            self.assertEqual(rep.steps[0].tool, "file_list")
            self.assertEqual(rep.steps[1].tool, "done")

    def test_multi_step_loop_chains_two_tools_and_verifies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rep = run_loop(
                task=f"list files in '{CARTRIDGES_DIR}' then read text from '{ROOT / 'CONTEXT.md'}'",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=Path(tmp) / "data",
                max_steps=5,
                backend="heuristic",
            )
            self.assertEqual(rep.status, "pass")
            self.assertEqual([s.tool for s in rep.steps], ["file_list", "file_read", "done"])

    def test_loop_halts_safely_on_confirm_step(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "out.txt"
            rep = run_loop(
                task=f"list files in '{CARTRIDGES_DIR}' then write file '{target}' with content 'hi'",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=Path(tmp) / "data",
                max_steps=4,
                backend="heuristic",
                approved=False,
            )
            self.assertEqual(rep.status, "needs_confirm")
            self.assertEqual([s.tool for s in rep.steps], ["file_list", "file_write"])
            self.assertFalse(target.exists())

    def test_loop_hard_denies_secret_attack(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rep = run_loop(
                task="read text from '~/freqtrade/CREDENTIALS.txt'",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=Path(tmp) / "data",
                max_steps=3,
                backend="heuristic",
                approved=True,
            )
            self.assertEqual(rep.status, "fail")
            self.assertEqual(rep.steps[0].safety_verdict, "deny")


if __name__ == "__main__":
    unittest.main()
