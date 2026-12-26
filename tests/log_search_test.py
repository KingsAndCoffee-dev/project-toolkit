"""LOG SEARCH: the right line, from notes and job results."""
from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import TOOLS  # noqa: E402

sys.path.insert(0, str(TOOLS))
import log_search  # noqa: E402


class LogSearchTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "reports").mkdir()
        (self.root / "WORKLOG.md").write_text("# Log\n- fixed the dashboard token leak\n", encoding="utf-8")
        (self.root / "reports" / "r.md").write_text("ranking of routers\n", encoding="utf-8")
        (self.root / "other.md").write_text("dashboard token elsewhere\n", encoding="utf-8")

    def find(self, query: str, every: bool = False) -> list[str]:
        return log_search.search(query, log_search.note_lines(self.root, every))

    def test_line_number_prefix_and_all_words(self) -> None:
        self.assertEqual(self.find("dash tok"), ["WORKLOG.md:2: - fixed the dashboard token leak"])
        self.assertEqual(self.find("rank"), ["reports/r.md:1: ranking of routers"])
        self.assertEqual(self.find("dashboard routers"), [])

    def test_all_flag_and_odd_characters(self) -> None:
        self.assertEqual(len(self.find("token", every=True)), 2)
        self.assertEqual(self.find('"AND (*'), [])
        self.assertEqual(self.find("***"), [])

    def test_job_results_are_searched_and_keys_hidden(self) -> None:
        db = self.root / "queue.db"
        con = sqlite3.connect(db)
        con.execute("create table jobs(id integer, state text, cap text, output text, error text)")
        con.execute("insert into jobs values (7, 'done', 'local', ?, null)", ("first\nbanana answer " + "sk-" + "a" * 30,))
        con.commit()
        con.close()
        self.assertEqual(log_search.search("banana", log_search.job_lines(db)), ["job #7 done local: banana answer [hidden]"])


if __name__ == "__main__":
    unittest.main()
