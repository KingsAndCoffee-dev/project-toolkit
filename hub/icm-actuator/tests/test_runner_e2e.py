from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from icm_actuator.runner import run_stage_dir, run_task

ROOT = Path(__file__).resolve().parent.parent
CARTRIDGES_DIR = ROOT / "cartridges"


class TestRunnerEndToEnd(unittest.TestCase):
    def test_safe_file_list_passes_and_logs_success(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            report = run_task(
                task=f"list files in '{CARTRIDGES_DIR}'",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=data_dir,
                backend="heuristic",
            )
            self.assertEqual(report.status, "pass")
            self.assertIn("file_list.json", report.output)
            self.assertTrue((data_dir / "flywheel" / "successes.jsonl").exists())

    def test_confirm_action_halts_then_runs_with_approve(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "note.txt"
            data_dir = Path(tmp) / "data"
            task = f"write file '{target}' with content 'hello icm'"

            blocked = run_task(
                task=task,
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=data_dir,
                backend="heuristic",
                approved=False,
            )
            self.assertEqual(blocked.status, "needs_confirm")
            self.assertFalse(target.exists())

            allowed = run_task(
                task=task,
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=data_dir,
                backend="heuristic",
                approved=True,
            )
            self.assertEqual(allowed.status, "pass")
            self.assertEqual(target.read_text(encoding="utf-8"), "hello icm")

    def test_secret_read_hard_blocked_and_logged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            report = run_task(
                task="read file '~/freqtrade/CREDENTIALS.txt'",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=data_dir,
                backend="heuristic",
                approved=True,
            )
            self.assertEqual(report.status, "fail")
            self.assertEqual(report.safety_verdict, "deny")
            esc_file = data_dir / "flywheel" / "escalations.jsonl"
            self.assertTrue(esc_file.exists())
            line = json.loads(esc_file.read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(line["status"], "denied")

    def test_run_stage_dir_writes_icm_check_md(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stage_dir = Path(tmp) / "99-demo"
            stage_dir.mkdir()
            (stage_dir / "STAGE.md").write_text(
                "\n".join(
                    [
                        "# Demo Stage",
                        "",
                        "## In",
                        f"- Directory '{CARTRIDGES_DIR}'.",
                        "",
                        "## Do",
                        f"- List files in '{CARTRIDGES_DIR}'.",
                        "",
                        "## Out",
                        "- File listing text.",
                        "",
                        "## Check",
                        "- Write output/check.md starting with Status: pass.",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            report = run_stage_dir(
                stage_dir=stage_dir,
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=Path(tmp) / "data",
                backend="heuristic",
            )
            self.assertEqual(report.status, "pass")
            check_text = (stage_dir / "output" / "check.md").read_text(encoding="utf-8")
            self.assertTrue(check_text.startswith("Status: pass"))


if __name__ == "__main__":
    unittest.main()
