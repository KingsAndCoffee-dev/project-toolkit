"""gate.py must run a local program through its symlink, not the resolved target, and record a push marker.

A venv's bin/python is a symlink; resolving it skips the venv and loses its packages.
Run: python3 -m unittest tests/gate_test.py
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATE = Path(__file__).resolve().parent.parent / "tools" / "gate.py"


def run_gate(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GATE), *args], cwd=root, capture_output=True, text=True)


class GateTests(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "symlinks need privileges on Windows")
    def test_runs_program_through_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "real.sh"
            target.write_text('#!/bin/sh\necho "$0"\n', encoding="utf-8")
            target.chmod(0o755)
            (root / "bin").mkdir()
            (root / "bin" / "link.sh").symlink_to(target)
            (root / "gate.json").write_text(json.dumps({"steps": [{"name": "link", "run": ["bin/link.sh"]}]}), encoding="utf-8")
            done = run_gate(root)
            log = (root / ".toolkit/logs/link.log").read_text(encoding="utf-8").strip()
            self.assertEqual(done.returncode, 0)
            self.assertTrue(log.endswith("bin/link.sh"), log)

    def test_marker_records_full_pass_and_partial_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            steps = [{"name": "ok", "fast": True, "run": [sys.executable, "-c", "pass"]},
                     {"name": "slow", "run": [sys.executable, "-c", "pass"]}]
            (root / "gate.json").write_text(json.dumps({"steps": steps}), encoding="utf-8")
            run_gate(root)
            marker = json.loads((root / ".toolkit/last-gate.json").read_text(encoding="utf-8"))
            self.assertTrue(marker["full"] and marker["passed"])
            run_gate(root, "--fast")
            marker = json.loads((root / ".toolkit/last-gate.json").read_text(encoding="utf-8"))
            self.assertFalse(marker["full"])

    def test_json_verdict_pass_and_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            steps = [
                {"name": "ok", "fast": True, "run": [sys.executable, "-c", "print('good')"]},
                {"name": "bad", "run": [sys.executable, "-c", "import sys; print('boom'); sys.exit(2)"]},
            ]
            (root / "gate.json").write_text(json.dumps({"steps": steps}), encoding="utf-8")

            # Passing fast run with --json
            ok_done = run_gate(root, "--fast", "--json")
            self.assertEqual(ok_done.returncode, 0, ok_done.stdout + ok_done.stderr)
            ok_data = json.loads(ok_done.stdout)
            self.assertEqual(ok_data["decision"], "pass")
            self.assertEqual(ok_data["status"], "pass")
            self.assertEqual(ok_data["failed"], 0)
            self.assertEqual(len(ok_data["steps"]), 1)
            self.assertEqual(ok_data["steps"][0]["name"], "ok")
            self.assertEqual(ok_data["steps"][0]["status"], "pass")
            self.assertIsInstance(ok_data["steps"][0]["seconds"], (int, float))
            self.assertIsInstance(ok_data["evidence"], list)
            self.assertTrue(ok_data["next_action"])

            # Failing full run with --json
            fail_done = run_gate(root, "--json")
            self.assertEqual(fail_done.returncode, 1, fail_done.stdout + fail_done.stderr)
            fail_data = json.loads(fail_done.stdout)
            self.assertEqual(fail_data["decision"], "fail")
            self.assertEqual(fail_data["status"], "fail")
            self.assertEqual(fail_data["failed"], 1)
            self.assertEqual([s["status"] for s in fail_data["steps"]], ["pass", "fail"])
            self.assertTrue(any("bad" in e and "boom" in e for e in fail_data["evidence"]))
            self.assertIn("bad", fail_data["next_action"])

    def test_plan_mode_verifies_paths_without_gate_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tools").mkdir()
            (root / "docs").mkdir()
            (root / "tools" / "real.py").write_text("print('ok')\n", encoding="utf-8")
            (root / "docs" / "guide.md").write_text("# Guide\n", encoding="utf-8")

            # Passing plan (no gate.json present)
            good_plan = root / "PLAN-ok.md"
            good_plan.write_text(
                "# Plan\n\n"
                "- Edit `tools/real.py` and read [guide](docs/guide.md#intro).\n"
                "- External link [docs](https://example.com/ignored) should be ignored.\n",
                encoding="utf-8",
            )
            ok_done = run_gate(root, "--mode", "plan", "--plan-file", str(good_plan), "--json")
            self.assertEqual(ok_done.returncode, 0, ok_done.stdout + ok_done.stderr)
            ok_data = json.loads(ok_done.stdout)
            self.assertEqual(ok_data["decision"], "pass")
            self.assertEqual(ok_data["failed"], 0)
            self.assertEqual(ok_data["steps"][0]["name"], "plan_paths")

            # Failing plan with missing backticked path and missing markdown link
            bad_plan = root / "PLAN-bad.md"
            bad_plan.write_text(
                "# Plan\n\n"
                "- Run `tools/missing_tool.py` and `tests/missing_test.py`.\n"
                "- See [spec](docs/does_not_exist.md).\n",
                encoding="utf-8",
            )
            fail_done = run_gate(root, "--mode", "plan", "--plan-file", str(bad_plan), "--json")
            self.assertEqual(fail_done.returncode, 1, fail_done.stdout + fail_done.stderr)
            fail_data = json.loads(fail_done.stdout)
            self.assertEqual(fail_data["decision"], "fail")
            self.assertEqual(fail_data["status"], "fail")
            self.assertEqual(fail_data["failed"], 3)
            joined = "\n".join(fail_data["evidence"])
            self.assertIn("tools/missing_tool.py", joined)
            self.assertIn("tests/missing_test.py", joined)
            self.assertIn("docs/does_not_exist.md", joined)

            # Human-readable plan mode failure output
            human_done = run_gate(root, "--mode", "plan", "--plan-file", str(bad_plan))
            self.assertEqual(human_done.returncode, 1)
            self.assertIn("FAIL plan_paths", human_done.stdout)
            self.assertIn("Status: fail: 3 missing path(s)", human_done.stdout)


if __name__ == "__main__":
    unittest.main()
