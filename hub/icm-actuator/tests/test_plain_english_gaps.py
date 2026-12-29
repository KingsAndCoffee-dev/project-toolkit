from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from icm_actuator.cartridges import load_cartridges
from icm_actuator.executors import execute_cartridge
from icm_actuator.fastpath import match_tier0_fastpath

ROOT = Path(__file__).resolve().parent.parent


class TestPlainEnglishGaps(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = load_cartridges(ROOT / "cartridges")
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "orchestrator" / "tests").mkdir(parents=True)
        (self.dir / "orchestrator" / "WORKLOG.md").write_text("\n".join(map(str, range(30))), encoding="utf-8")
        (self.dir / "node_modules").mkdir()
        (self.dir / "node_modules" / "WORKLOG.md").write_text("x", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def act(self, task: str, cwd: Path | None = None):
        return match_tier0_fastpath(task, self.reg, cwd=cwd or self.dir)

    def run_act(self, task: str):
        a = self.act(task)
        return execute_cartridge(self.reg[a["tool"]], a["args"], cwd=self.dir)

    def test_named_folder_is_used(self) -> None:
        for task in ("git status of the orchestrator folder", "git status in orchestrator"):
            self.assertEqual(Path(self.act(task)["args"]["repo_path"]), self.dir / "orchestrator", task)
        self.assertEqual(Path(self.act("git status of this repo")["args"]["repo_path"]), self.dir)

    def test_run_the_tests(self) -> None:
        a = self.act("run the tests", cwd=self.dir / "orchestrator")
        self.assertEqual(a["tool"], "unittest_run")
        self.assertIsNone(self.act("run the tests"))

    def test_find_files_searches_and_skips_node_modules(self) -> None:
        res = self.run_act("find files named WORKLOG.md")
        self.assertEqual(res.output, "orchestrator/WORKLOG.md")
        self.assertIn("No files", self.run_act("find files named nope.txt").output)

    def test_first_n_lines(self) -> None:
        res = self.run_act("read the first 3 lines of orchestrator/WORKLOG.md")
        self.assertEqual(res.output.splitlines()[:3], ["0", "1", "2"])
        self.assertEqual(len(res.output.splitlines()), 4)

    def test_disk_space(self) -> None:
        res = self.run_act("how much disk space is free")
        self.assertIn("GB free", res.output)


if __name__ == "__main__":
    unittest.main()
