"""Tests for tools/lessons.py."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import TOOLS, run

sys.path.insert(0, str(TOOLS))
import lessons


class LessonsTests(unittest.TestCase):
    def test_add_and_find_lessons(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lp = Path(tmp) / "lessons.jsonl"
            lessons.add_lesson("ios build signing", "missing provisioning profile", "run fastlane match", tags=["ios", "build"], path=lp)
            lessons.add_lesson("docker compose db", "port 5432 conflict", "stop local postgres", tags=["docker", "db"], path=lp)
            hits = lessons.find_lessons("ios provisioning build error", path=lp, limit=3)
            self.assertEqual(len(hits), 1)
            self.assertIn("fastlane match", hits[0]["fix"])

    def test_record_win_and_candidates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lp = Path(tmp) / "lessons.jsonl"
            for i in range(3):
                lessons.record_win("lint:local", f"ran lint {i}", path=lp)
            lessons.record_win("deploy:codex", "deployed once", path=lp)
            cands = lessons.script_candidates(path=lp, min_count=3)
            self.assertEqual(len(cands), 1)
            self.assertEqual(cands[0]["pattern"], "lint:local")
            self.assertEqual(cands[0]["count"], 3)

    def test_cli_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lp = Path(tmp) / "lessons.jsonl"
            r1 = run("lessons.py", "--path", str(lp), "add", "--task", "python test", "--failure", "ImportError", "--fix", "add sys.path", cwd=TOOLS.parent)
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            r2 = run("lessons.py", "--path", str(lp), "find", "python ImportError", "--json", cwd=TOOLS.parent)
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            data = json.loads(r2.stdout)
            self.assertEqual(len(data), 1)
            self.assertEqual(data[0]["fix"], "add sys.path")


if __name__ == "__main__":
    unittest.main()
