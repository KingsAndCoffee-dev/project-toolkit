"""Tests for tools/scoreboard.py and ai_router scoreboard integration."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import TOOLS, run

sys.path.insert(0, str(TOOLS))
import ai_router
import scoreboard


class ScoreboardTests(unittest.TestCase):
    def test_best_ai_prefers_reliability_then_cost(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "scoreboard.db"
            # claude: 100% pass, expensive; codex: 100% pass, cheaper; gemini: 50% pass
            for _ in range(2):
                scoreboard.record_run("audit", "claude", 1500, 0, True, db_path=db)
                scoreboard.record_run("audit", "codex", 1800, 0, True, db_path=db)
            scoreboard.record_run("audit", "gemini", 900, 0, True, db_path=db)
            scoreboard.record_run("audit", "gemini", 900, 1, False, db_path=db)
            ranked = scoreboard.best_ai("audit", db_path=db, min_runs=2)
            self.assertEqual([r["ai"] for r in ranked], ["codex", "claude", "gemini"])

    def test_ai_router_uses_scoreboard_pick(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "scoreboard.db"
            for _ in range(3):
                scoreboard.record_run("tests", "codex", 1200, 0, True, db_path=db)
            res = ai_router.route_task("general coding task", task_type="tests", scoreboard_db=db)
            self.assertEqual(res["tier"], "tier3-codex")
            self.assertTrue(any("Scoreboard:" in r for r in res["reasons"]))

    def test_cli_record_and_best(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "scoreboard.db"
            for _ in range(2):
                r = run("scoreboard.py", "--db", str(db), "record", "--task-type", "refactor", "--ai", "claude", "--duration-ms", "2000", "--pass", cwd=TOOLS.parent)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r2 = run("scoreboard.py", "--db", str(db), "best", "--task-type", "refactor", "--json", cwd=TOOLS.parent)
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            data = json.loads(r2.stdout)
            self.assertEqual(data[0]["ai"], "claude")
            self.assertEqual(data[0]["pass_rate"], 1.0)


if __name__ == "__main__":
    unittest.main()
