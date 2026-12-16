"""DESIGN SPEC: element maps are read and compared by the numbers, and the recorder works when a browser is present."""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from support import TOOLS, ROOT, write  # noqa: E402
import design_spec as ds  # noqa: E402


def el(i: int, parent: int, tag: str, text: str, x: int, y: int, w: int, h: int, **style: str) -> dict:
    base = {"color": "rgb(0, 0, 0)", "bg": "", "font": "Outfit", "size": "16px", "weight": "400", "radius": "0px"}
    return {"id": i, "parent": parent, "el": tag, "tag": tag, "role": "", "text": text, "x": x, "y": y, "w": w, "h": h, "style": {**base, **style}}


REF = {"source": "ref.html", "viewport": {"width": 1440, "height": 900}, "page": {"w": 1440, "h": 900}, "elements": [
    el(0, -1, "body", "", 0, 0, 1440, 900), el(1, 0, "button", "Save", 100, 200, 120, 44, radius="10px", bg="rgb(139, 90, 43)"),
    el(2, 0, "h1", "Hello", 100, 100, 300, 40, size="32px", weight="800")]}


class Compare(unittest.TestCase):
    def test_identical_pages_pass(self) -> None:
        notes, tally = ds.compare(copy.deepcopy(REF), REF, 8)
        self.assertEqual((notes, tally["matched"]), ([], 3))

    def test_reports_each_kind_of_difference_by_the_numbers(self) -> None:
        built = copy.deepcopy(REF)
        built["elements"][1].update(x=140, w=90)            # moved and resized
        built["elements"][1]["style"]["radius"] = "999px"   # a pill where a 10px corner was specified
        del built["elements"][2]                            # the heading is gone
        notes, tally = ds.compare(built, REF, 8)
        text = "\n".join(notes)
        self.assertEqual((tally["moved"], tally["resized"], tally["restyled"], tally["missing"]), (1, 1, 1, 1), text)
        self.assertIn("radius: 999px -> should be 10px", text)

    def test_small_differences_inside_the_tolerance_pass(self) -> None:
        built = copy.deepcopy(REF)
        built["elements"][1]["x"] = 105
        self.assertEqual(ds.compare(built, REF, 8)[1]["moved"], 0)

    def test_different_widths_are_refused_not_guessed(self) -> None:
        built = copy.deepcopy(REF)
        built["viewport"]["width"] = 390
        with self.assertRaises(SystemExit) as caught:
            ds.compare(built, REF, 8)
        self.assertIn("same width", str(caught.exception))

    def test_summary_nests_and_cli_exit_codes(self) -> None:
        self.assertIn("  - button", ds.summary(REF))
        with tempfile.TemporaryDirectory() as tmp:
            a = write(Path(tmp), "a.json", json.dumps(REF))
            bad = copy.deepcopy(REF)
            bad["elements"][2]["text"] = "Other"
            b = write(Path(tmp), "b.json", json.dumps(bad))
            run = lambda *x: subprocess.run([sys.executable, str(TOOLS / "design_spec.py"), *x], capture_output=True, text=True)
            self.assertEqual(run("compare", str(a), str(a)).returncode, 0)
            self.assertEqual(run("compare", str(b), str(a)).returncode, 1)
            self.assertEqual(run("summary", str(write(Path(tmp), "junk.json", "[]"))).returncode, 1)


def playwright_ready() -> bool:
    return bool(shutil.which("node")) and subprocess.run(["node", "-e", "require('playwright')"], capture_output=True).returncode == 0


@unittest.skipUnless(playwright_ready(), "optional: Node and Playwright are not installed")
class Recorder(unittest.TestCase):
    def test_records_real_positions_and_styles_and_round_trips_through_compare(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            page = write(Path(tmp), "p.html", '<!doctype html><body style="margin:0"><button style="position:absolute;left:30px;top:50px;width:120px;'
                                              'height:44px;border-radius:10px;background:#8B5A2B;border:0">Save</button></body>')
            spec = Path(tmp) / "s.json"
            done = subprocess.run(["node", str(TOOLS / "element_map.cjs"), str(page), "--out", str(spec)], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            button = next(e for e in json.loads(spec.read_text())["elements"] if e["tag"] == "button")
            self.assertEqual((button["x"], button["y"], button["w"], button["h"]), (30, 50, 120, 44))
            self.assertEqual(button["style"]["radius"], "10px")
            self.assertEqual(ds.compare(json.loads(spec.read_text()), json.loads(spec.read_text()), 1)[1]["missing"], 0)


if __name__ == "__main__":
    unittest.main()
