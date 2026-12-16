"""ROAST RENDER: needs Node and Playwright; skipped (not failed) when they are missing."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import run, write  # noqa: E402


def playwright_ready() -> bool:
    if not shutil.which("node"):
        return False
    return subprocess.run(["node", "-e", "require('playwright')"], capture_output=True).returncode == 0


@unittest.skipUnless(playwright_ready(), "optional: Node and Playwright are not installed")
class UiRenderTests(unittest.TestCase):
    def test_flags_what_regex_cannot_see_and_passes_a_good_page(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad = write(root, "bad.html", '<!doctype html><body style="margin:0"><p style="color:#bbb">faint</p>'
                                          '<a href="#" style="display:block;width:20px;height:20px;outline:none">x</a>'
                                          '<div style="width:900px">wide</div></body>')
            good = write(root, "good.html", '<!doctype html><body style="margin:0"><p style="color:#111">ok</p>'
                                            '<button style="width:120px;height:48px;font-size:16px">Go</button></body>')
            out = run("ui_render.cjs", str(bad), cwd=root)
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
            for rule in ("CONTRAST", "TAP_TARGET", "OVERFLOW", "FOCUS_RING"):
                self.assertIn(rule, out.stdout)
            ok = run("ui_render.cjs", str(good), "--shots", str(root / "shots"), cwd=root)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertTrue((root / "shots" / "375.png").exists())


if __name__ == "__main__":
    unittest.main()
