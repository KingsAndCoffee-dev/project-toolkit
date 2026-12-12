import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import design_scan  # noqa: E402


class DesignScan(unittest.TestCase):
    def test_merge_keeps_written_rules_and_replaces_only_the_auto_block(self):
        first = design_scan.merge("# Profile\n\nKeep me.\n", f"{design_scan.START}\nold\n{design_scan.END}")
        second = design_scan.merge(first, f"{design_scan.START}\nnew\n{design_scan.END}")
        self.assertIn("Keep me.", second)
        self.assertIn("new", second)
        self.assertNotIn("old", second)

    def test_near_colors_are_suggested_as_swaps(self):
        found = {key: design_scan.Counter() for key in ("colors", "radii", "fonts", "sizes", "slop")}
        found["colors"]["#FF8A3E"] = 3
        self.assertTrue(any("Swap `#FF8A3E`" in s for s in design_scan.suggestions(found, "orange #FF8A3D")))


if __name__ == "__main__":
    unittest.main()
