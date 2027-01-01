"""BOX MAP: needs Node and Chrome (or its path in CHROME); skipped (not failed) when either is missing."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import TOOLS, write  # noqa: E402

CHROME = next((p for p in (os.environ.get("CHROME"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                          "/usr/bin/google-chrome", "/usr/bin/chromium") if p and Path(p).exists()), None)
NESTED = ('<!doctype html><body><div class="card" style="background:#333;padding:20px">'
          '<div class="inner" style="border:1px solid #999;padding:20px">'
          '<button class="btn" style="background:#fa0;width:120px;height:44px">Go</button></div></div>'
          '<div style="position:absolute;top:300px;width:90px;height:90px;background:#333;visibility:hidden">x</div></body>')
FLAT = '<!doctype html><body><p>Words</p><button class="btn" style="background:#fa0;width:120px;height:44px">Go</button></body>'


@unittest.skipUnless(CHROME and shutil.which("node"), "optional: Node and Chrome are not both installed")
class BoxMapTests(unittest.TestCase):
    def go(self, root: Path, page: str, *extra: str) -> subprocess.CompletedProcess:
        url = write(root, "page.html", page).as_uri()
        return subprocess.run(["node", str(TOOLS / "box_map.cjs"), str(root / "out"), url, *extra],
                              capture_output=True, text=True, timeout=60)

    def test_flags_a_box_inside_a_box(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = self.go(Path(tmp), NESTED, "--keep", ".btn")
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
            self.assertIn("2 boxes, 1 kept on purpose, 1 too deep", out.stdout)
            self.assertIn("NESTED depth 1  div.inner", out.stdout)

    def test_passes_a_flat_screen_and_takes_a_picture(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = self.go(Path(tmp), FLAT)
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            self.assertEqual(len(list((Path(tmp) / "out").glob("*.png"))), 1)

    def test_missing_page_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = subprocess.run(["node", str(TOOLS / "box_map.cjs"), tmp, (Path(tmp) / "none.html").as_uri()],
                                 capture_output=True, text=True, timeout=60)
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)


if __name__ == "__main__":
    unittest.main()
