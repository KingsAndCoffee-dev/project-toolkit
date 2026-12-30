from __future__ import annotations

import subprocess
import unittest
from pathlib import Path
from unittest import mock

from icm_actuator import executors
from icm_actuator.cartridges import load_cartridges
from icm_actuator.executors import execute_cartridge
from icm_actuator.fastpath import match_tier0_fastpath

ROOT = Path(__file__).resolve().parent.parent


class TestWebActions(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = load_cartridges(ROOT / "cartridges")

    def act(self, task: str):
        hit = match_tier0_fastpath(task, self.reg)
        return (hit["tool"], hit["args"]) if hit else None

    def test_screenshot_with_clicks_and_of_every_menu(self) -> None:
        self.assertEqual(self.act("take a screenshot of http://localhost:2567 after clicking Play then Settings"),
                         ("screenshot", {"url": "http://localhost:2567", "steps": "Play then Settings", "every": ""}))
        self.assertEqual(self.act("take screenshots of every single menu and button on localhost:2567"),
                         ("screenshot", {"url": "http://localhost:2567", "steps": "", "every": "--all"}))
        self.assertEqual(self.act("screenshot https://example.com/a?b=1"),
                         ("screenshot", {"url": "https://example.com/a?b=1", "steps": "", "every": ""}))

    def test_search_github_is_research(self):
        from icm_actuator.fastpath import RESEARCH_RE
        m = RESEARCH_RE.match("search GitHub for screenshot diff tools")
        self.assertEqual(m.group(1), "screenshot diff tools")

    def test_screenshot_size_wait_folder_and_commas(self) -> None:
        self.assertEqual(self.act("screenshot http://localhost:5190/a?go=x,y at size 390x844, wait 8000, out docs/shots/phone"),
                         ("screenshot", {"url": "http://localhost:5190/a?go=x,y", "steps": "", "every": "",
                                         "size": "390x844", "wait": "8000", "out": "docs/shots/phone"}))

    def test_research_and_tool_find(self) -> None:
        self.assertEqual(self.act("research pixel font library"), ("tool_research", {"query": "pixel font library"}))
        self.assertEqual(self.act("search the web for game ui kit"), ("tool_research", {"query": "game ui kit"}))
        self.assertEqual(self.act("which tool can take screenshots?"), ("tool_find", {"query": "take screenshots"}))

    def test_other_tasks_and_chained_commands_are_left_alone(self) -> None:
        self.assertEqual(self.act("git status")[0], "git_status")
        for task in ("screenshot http://localhost:1 && rm x", "delete the screenshots of http://localhost:1", "take a screenshot"):
            self.assertIsNone(self.act(task), task)

    def test_commands_reach_the_toolkit_with_enough_time(self) -> None:
        done = subprocess.CompletedProcess([], 0, "Status: pass", "")
        with mock.patch.object(executors.subprocess, "run", return_value=done) as run:
            res = execute_cartridge(self.reg["screenshot"], {"url": "http://localhost:1", "steps": "Play", "every": ""})
        cmd = run.call_args.args[0]
        self.assertTrue(res.ok)
        self.assertEqual((cmd[0], cmd[2:4], run.call_args.kwargs["timeout"]), ("node", ["http://localhost:1", "--steps=Play"], 900))

    def test_toolkit_beside_this_folder_is_used(self) -> None:
        beside = ROOT.parent / "project-toolkit" / "tools" / "gate.py"
        if not beside.exists() or Path("~/Downloads/project-toolkit-main").expanduser().exists():
            self.skipTest("only where the toolkit sits beside this folder")
        self.assertEqual(executors._toolkit_path("~/Downloads/project-toolkit-main/tools/gate.py"), beside)


if __name__ == "__main__":
    unittest.main()
