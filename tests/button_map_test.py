"""BUTTON MAP: needs Electron (on PATH, or its path in ELECTRON); skipped (not failed) when it is missing."""
import functools
import http.server
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import TOOLS, write  # noqa: E402

ELECTRON = os.environ.get("ELECTRON") or shutil.which("electron")
# npm's .cmd launcher on Windows fails to find node when Python starts it, so use the program behind it
if ELECTRON and ELECTRON.lower().endswith(".cmd"):
    real = Path(ELECTRON).parent / "node_modules" / "electron" / "dist" / "electron.exe"
    ELECTRON = str(real) if real.is_file() else ELECTRON

# A closed <details> menu over a button, a fixed bottom bar over content below the fold, one tiny link,
# and four pages on the same local server, so link checks run over real HTTP.
PAGE = ('<!doctype html><body style="margin:0;height:3000px">'
        '<details><summary style="display:block;height:48px">Menu</summary>'
        '<nav style="position:fixed;top:60px;left:0;right:0"><a href="#home" style="display:block;height:48px">Home</a></nav></details>'
        '<a href="#quote" style="position:absolute;top:80px;left:0;width:200px;height:48px">Get a Quote</a>'
        '<a href="#below" style="position:absolute;top:800px;left:0;width:200px;height:48px">Below the fold</a>'
        '<nav style="position:fixed;bottom:0;left:0;right:0"><a href="#call" style="display:block;height:60px">Call</a></nav>'
        '<a href="#tiny" style="position:absolute;top:400px;left:0;width:30px;height:20px">Tiny</a>'
        + ''.join(f'<a href="p{i}.html" style="position:absolute;top:{1000 + 60 * i}px;left:0;width:200px;height:48px">Page {i}</a>'
                  for i in range(1, 5))
        + '</body>')


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


@unittest.skipUnless(ELECTRON, "optional: Electron is not installed")
class ButtonMapTests(unittest.TestCase):
    def test_ignores_closed_menus_and_fixed_bars_but_flags_small_links(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root, "page.html", PAGE)
            for i in range(1, 5):
                write(root, f"p{i}.html", "<!doctype html><p>" + "x" * 100_000)
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=tmp))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                url = f"http://127.0.0.1:{server.server_address[1]}/page.html"
                out = subprocess.run([ELECTRON, str(TOOLS / "button_map.cjs"), str(root / "out"), url],
                                     capture_output=True, text=True, timeout=180)
            finally:
                server.shutdown()
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            problems = (root / "out" / "PROBLEMS.md").read_text(encoding="utf-8")
            self.assertNotIn("no label", problems)
            self.assertNotIn("overlap", problems)
            self.assertNotIn("link fails", problems)
            self.assertIn('"Tiny" 30x20', problems)


if __name__ == "__main__":
    unittest.main()
