"""The five toolkit-written skills are valid shelf entries and stay short."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import ROOT, TOOLS  # noqa: E402

sys.path.insert(0, str(TOOLS))
import library  # noqa: E402

OURS = ("handoff", "grilling", "gate-integrity", "second-look", "silent-failures")


class ShelfSkillTests(unittest.TestCase):
    def test_each_is_a_valid_short_skill_on_the_shelf(self) -> None:
        shelf = {meta["name"] for meta, _ in library.shelf_items()}
        for name in OURS:
            with self.subTest(skill=name):
                raw = (ROOT / "starter-shelf" / name / "SKILL.md").read_bytes()
                self.assertIn(name, shelf)
                self.assertIsNone(library.skill_problem(name, {"SKILL.md": raw}))
                self.assertLess(len(raw), 2000)


if __name__ == "__main__":
    unittest.main()
