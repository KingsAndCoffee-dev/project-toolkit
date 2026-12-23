import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import design_scan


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


class DesignScanRuns(unittest.TestCase):
    def test_the_command_runs_end_to_end_without_writing_when_dry(self):
        import os
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            home, proj = Path(tmp) / "home", Path(tmp) / "site"
            (proj / "src").mkdir(parents=True)
            (proj / "src" / "a.css").write_text("a { color: #112233; border-radius: 6px; font-family: 'Outfit'; }\n")
            done = subprocess.run([sys.executable, str(Path(design_scan.__file__)), str(proj), "--dry"], capture_output=True, text=True,
                                  env={**os.environ, "HOME": str(home), "USERPROFILE": str(home)})
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("Status: pass", done.stdout)
            self.assertTrue((proj / ".toolkit" / "design-report.md").is_file())
            self.assertFalse((home / "Developer").exists())


if __name__ == "__main__":
    unittest.main()
