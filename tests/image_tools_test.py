"""Edge Cleaner and Image Batch: the right prompts pull them up, and they do their job offline."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import image_batch
import tool_first

try:
    import edge_clean
    import numpy as np
    import slice_sheet
except ImportError:
    edge_clean = None


class ImageTools(unittest.TestCase):
    def test_prompts_pull_the_tool(self):
        rows = tool_first.index()
        for ask, tool in (("make sure all the edges are crisp and clean with no marks", "edge_clean.py"),
                          ("remove the halo and specks around these icons", "edge_clean.py"),
                          ("generate a UI kit with GPT images with transparent backgrounds", "image_batch.py"),
                          ("have chatgpt make ten concept sheets of buttons", "image_batch.py"),
                          ("split all sheets into separate transparent PNGs", "slice_sheet.py"),
                          ("erase the baked-in text to make blank button frames", "art_blank.py")):
            self.assertIn(tool, [h["name"] for h in tool_first.match(ask, rows)], ask)
        self.assertNotIn("edge_clean.py", [h["name"] for h in tool_first.match("clean up the old log files", rows)])

    @unittest.skipUnless(edge_clean, "needs numpy")
    def test_sheet_is_cut_into_items(self):
        image = np.zeros((100, 200, 4), np.uint8)
        image[10:40, 10:60] = 255    # first item
        image[10:40, 63:70] = 255    # 3 px away: same item
        image[10:40, 120:160] = 255  # second item
        image[60:90, 10:40] = 255    # second row
        image[95:97, 190:192] = 255  # too small to keep
        found = slice_sheet.pieces(image, gap=6)
        self.assertEqual([(x, y, c.shape[1], c.shape[0]) for x, y, c in found],
                         [(10, 10, 60, 30), (120, 10, 40, 30), (10, 60, 30, 30)])

    def test_prompt_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "p.md"
            f.write_text("## Style\nflat\nRef: a.png\n### 01 Buttons\nfour\n### 02 Icons\nsix\nRef: b.png\n", encoding="utf-8")
            jobs = image_batch.jobs(f)
        self.assertEqual([(n, p, [r.name for r in refs]) for n, p, refs in jobs],
                         [("01-buttons", "flat\n\nfour", ["a.png"]), ("02-icons", "flat\n\nsix", ["a.png", "b.png"])])

    @unittest.skipUnless(edge_clean, "needs numpy")
    def test_specks_and_haze_go(self):
        image = np.zeros((60, 60, 4), np.uint8)
        image[10:50, 10:50] = (200, 100, 50, 255)  # a plate
        image[2:4, 2:4] = (255, 0, 0, 255)         # a speck
        image[52:58, 10:50] = (0, 255, 0, 40)      # haze
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.png"
            edge_clean.write(src, image)
            out = edge_clean.read(edge_clean.clean(src))
        self.assertEqual(out[..., 3][2:4, 2:4].max(), 0)
        self.assertEqual(out[..., 3][52:58].max(), 0)
        self.assertEqual(out[30, 30].tolist(), [200, 100, 50, 255])
        self.assertEqual(out[11, 30].tolist()[:3], [16, 27, 40])  # ink outline


if __name__ == "__main__":
    unittest.main()
