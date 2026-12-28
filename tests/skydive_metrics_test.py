"""Tests for tools/skydive_metrics.py: paired baseline, missing runtime data, and privacy."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import make_repo, run, write


class SkydiveMetricsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = make_repo(Path(self._tmp.name) / "p", {"README.md": "# test\n"})

    def test_empty_log_reports_missing_runtime_data_without_inventing_numbers(self) -> None:
        res = run("skydive_metrics.py", "report", "--json", cwd=self.repo)
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["data_completeness"]["total_runs"], 0)
        self.assertEqual(data["data_completeness"]["paired_tasks"], 0)
        for info in data["measured"].values():
            self.assertEqual(info["status"], "missing_runtime_data")
            self.assertEqual(info["paired_n"], 0)
        self.assertEqual(data["estimates"]["note_tokens_estimate_total"], 0)

    def test_paired_baseline_computes_measured_deltas_and_excludes_unpaired(self) -> None:
        note = write(self.repo, "notes/task1.md", "# Task 1\n- Check auth\n" * 4)
        r1 = run(
            "skydive_metrics.py", "record",
            "--task-id", "task-1", "--mode", "notes_off", "--engine", "claude",
            "--prompt-tokens", "4000", "--completion-tokens", "1000",
            "--turns", "4", "--duration-s", "20.0", "--passed", "no",
            cwd=self.repo,
        )
        self.assertEqual(r1.returncode, 0, r1.stderr)
        r2 = run(
            "skydive_metrics.py", "record",
            "--task-id", "task-1", "--mode", "notes_on", "--engine", "claude",
            "--note-file", str(note),
            "--prompt-tokens", "3000", "--completion-tokens", "800",
            "--turns", "2", "--duration-s", "12.0", "--passed", "yes",
            cwd=self.repo,
        )
        self.assertEqual(r2.returncode, 0, r2.stderr)
        # Unpaired task should not affect paired baseline deltas.
        r3 = run(
            "skydive_metrics.py", "record",
            "--task-id", "unpaired-task", "--mode", "notes_on",
            "--prompt-tokens", "100", "--completion-tokens", "50",
            cwd=self.repo,
        )
        self.assertEqual(r3.returncode, 0, r3.stderr)

        rep = run("skydive_metrics.py", "report", "--json", cwd=self.repo)
        self.assertEqual(rep.returncode, 0, rep.stderr)
        data = json.loads(rep.stdout)
        self.assertEqual(data["data_completeness"]["paired_tasks"], 1)
        self.assertEqual(data["data_completeness"]["unpaired_tasks"], 1)
        tot = data["measured"]["total_tokens"]
        self.assertEqual(tot["status"], "measured")
        self.assertEqual(tot["paired_n"], 1)
        self.assertEqual(tot["notes_off_mean"], 5000.0)
        self.assertEqual(tot["notes_on_mean"], 3800.0)
        self.assertEqual(tot["delta"], -1200.0)
        self.assertEqual(tot["delta_pct"], -24.0)
        self.assertEqual(data["measured"]["turns"]["delta"], -2.0)
        self.assertEqual(data["measured"]["pass_rate"]["delta"], 1.0)
        self.assertGreater(data["estimates"]["note_tokens_estimate_total"], 0)
        self.assertGreater(data["estimates"]["note_bytes_measured_total"], 0)

    def test_missing_runtime_fields_stay_unmeasured_and_note_contents_never_stored(self) -> None:
        secret_text = "SECRET_API_KEY=sk-test-do-not-log-this-content\n"
        note = write(self.repo, "notes/secret_note.md", secret_text)
        run("skydive_metrics.py", "record", "--task-id", "t2", "--mode", "notes_off", cwd=self.repo)
        run(
            "skydive_metrics.py", "record", "--task-id", "t2", "--mode", "notes_on",
            "--note-file", str(note), cwd=self.repo,
        )
        log_text = (self.repo / ".toolkit" / "skydive-metrics.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("SECRET_API_KEY", log_text)
        self.assertNotIn("sk-test-do-not-log-this-content", log_text)
        self.assertNotIn("secret_note.md", log_text)

        rep = run("skydive_metrics.py", "report", "--json", cwd=self.repo)
        data = json.loads(rep.stdout)
        self.assertEqual(data["measured"]["total_tokens"]["status"], "missing_runtime_data")
        self.assertEqual(data["data_completeness"]["missing_runtime_fields"]["prompt_tokens"], 2)
        self.assertGreater(data["estimates"]["note_tokens_estimate_total"], 0)

    def test_invalid_inputs_rejected(self) -> None:
        bad_id = run("skydive_metrics.py", "record", "--task-id", "../bad", "--mode", "notes_on", cwd=self.repo)
        self.assertNotEqual(bad_id.returncode, 0)
        bad_tok = run(
            "skydive_metrics.py", "record", "--task-id", "ok-1", "--mode", "notes_on",
            "--prompt-tokens", "-5", cwd=self.repo,
        )
        self.assertNotEqual(bad_tok.returncode, 0)


if __name__ == "__main__":
    unittest.main()
