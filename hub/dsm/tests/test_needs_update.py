import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dsm import setup


class NeedsUpdateTest(unittest.TestCase):
    def test_new_files_under_a_running_app_are_noticed(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder)
            (app / "dsm").mkdir()
            (app / "dsm" / "a.py").write_text("old", encoding="utf-8")
            started = setup.stamp(app)
            self.assertEqual(setup.stamp(app), started)
            (app / "dsm" / "a.py").write_text("new", encoding="utf-8")  # a release copied over it
            self.assertNotEqual(setup.stamp(app), started)


if __name__ == "__main__":
    unittest.main()
