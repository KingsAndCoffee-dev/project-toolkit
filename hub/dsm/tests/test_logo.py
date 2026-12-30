"""Every icon the page names is one the dashboard serves and the folder holds."""
import json
import re
import sys
import unittest
from pathlib import Path

ORC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORC))
from dsm import controller  # noqa: E402


class LogoTests(unittest.TestCase):
    def test_named_icons_exist_and_are_served(self):
        page = (ORC / "ui/index.html").read_text(encoding="utf-8")
        manifest = json.loads((ORC / "ui/manifest.webmanifest").read_text(encoding="utf-8"))
        named = re.findall(r'(?:href|src)="/((?:logo|manifest)[^"]*)"', page) + [i["src"].lstrip("/") for i in manifest["icons"]]
        self.assertGreaterEqual(len(named), 5)
        for name in named:
            self.assertIn(name, controller.ASSETS)
            self.assertTrue((ORC / "ui" / name).stat().st_size, name)


if __name__ == "__main__":
    unittest.main()
