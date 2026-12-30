"""Open folder: File Explorer on a project's folder, and nothing outside the workspace."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsm import lead, wizard  # noqa: E402


class RevealTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve() / "root"
        (self.root / "cake shop").mkdir(parents=True)

    def act(self, name):
        with mock.patch.object(wizard, "_show_folder") as shown:
            out = lead.act({"op": "reveal", "name": name}, self.root, self.root.parent / "home", None)
        return out, shown

    def test_opens_the_projects_own_folder(self):
        out, shown = self.act("cake shop")
        shown.assert_called_once_with(self.root / "cake shop")
        self.assertEqual(out, {"opened": str(self.root / "cake shop")})

    def test_nothing_else_can_be_opened(self):
        for name in ("..", "../..", str(self.root.parent), "cake shop/..", "missing", "", None, 3):
            with self.assertRaises(ValueError, msg=repr(name)):
                self.act(name)


if __name__ == "__main__":
    unittest.main()
