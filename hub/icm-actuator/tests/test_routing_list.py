"""Example requests and the tool each must reach ("escalate": no tool fits, or no single winner)."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from icm_actuator.cartridges import load_cartridges, route_cartridges
from icm_actuator.runner import run_task

CARTRIDGES_DIR = Path(__file__).resolve().parent.parent / "cartridges"

CASES = [
    ("research: new small open weight models for 4GB and 8GB GPUs, coding and tool calling", "tool_research"),
    ("Research: how to install and write a commit hook", "tool_research"),
    ("research : open tasks queue libraries", "tool_research"),
    ("research pixel font library", "tool_research"),
    ("search the web for game ui kit", "tool_research"),
    ("search github for pdf parsers", "tool_research"),
    ("git status", "git_status"),
    ("whats changed", "git_status"),
    ("check git diff in this repo", "git_status"),
    ("list files in ./cartridges", "file_list"),
    ("read README.md", "file_read"),
    ("my todos", "ai_todo_read"),
    ("read ai todo", "ai_todo_read"),
    ("run gate --fast", "gate_fast"),
    ("run royal roast gate precommit check", "royal_roast_gate"),
    ("disk space", "disk_free"),
    ("find a tool for resizing images", "tool_find"),
    ("which tool can check links", "tool_find"),
    ("screenshot http://localhost:3000", "screenshot"),
    ("run the unittest suite in tests", "unittest_run"),
    ("book a flight to Vilnius", "escalate"),
    ("what is my bank balance", "escalate"),
    ("send an email to the team", "escalate"),
    ("order groceries for tonight", "escalate"),
    ("sing me a lullaby", "escalate"),
    ("paint the fence blue", "escalate"),
    ("what is the weather forecast", "escalate"),
    ("trigger apple shortcut 'Morning Brief'", "escalate"),
    ("open the finder app on macos", "escalate"),
]


class RoutingList(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = load_cartridges(CARTRIDGES_DIR)
        windows = mock.patch.object(sys, "platform", "win32")  # macOS tools are hidden there
        windows.start()
        self.addCleanup(windows.stop)

    def pick(self, task: str, registry=None) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            report = run_task(task, CARTRIDGES_DIR, Path(tmp), backend="heuristic", dry_run=True,
                              registry=registry or self.reg)
        return report.action.get("tool", "")

    def test_routing_list(self) -> None:
        self.assertGreaterEqual(len(CASES), 25)
        for task, expected in CASES:
            with self.subTest(task=task):
                self.assertEqual(self.pick(task), expected)

    def test_tie_escalates(self) -> None:
        first = self.reg["ai_todo_read"]
        tied = [(first, 3.5), (self.reg["tool_research"], 3.5)]
        with mock.patch("icm_actuator.runner.route_cartridges", return_value=tied):
            self.assertEqual(self.pick("zzz"), "escalate")

    def test_macos_tools_hidden_on_windows(self) -> None:
        names = {c.name for c, _ in route_cartridges("open the finder app on macos", self.reg, top_k=50)}
        self.assertFalse(names & {"macos_open", "macos_shortcut"})


if __name__ == "__main__":
    unittest.main()
