import tempfile
import unittest
from pathlib import Path

from icm_actuator.cartridges import load_cartridges
from icm_actuator.executors import execute_cartridge
from icm_actuator.fastpath import match_tier0_fastpath

REGISTRY = load_cartridges(Path(__file__).resolve().parents[1] / "cartridges")


class TextSearchTests(unittest.TestCase):
    def run_task(self, task: str, root: Path):
        hit = match_tier0_fastpath(task, REGISTRY, root)
        self.assertIsNotNone(hit, task)
        return execute_cartridge(REGISTRY[hit["tool"]], hit["args"], cwd=root)

    def test_finds_lines_and_never_reads_secret_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "src").mkdir()
            (root / "src" / "a.py").write_text("x = 1\ndef write_it():  # a|b\n", encoding="utf-8")
            (root / ("." + "env")).write_text("def write_it = hidden\n", encoding="utf-8")  # a fake secret file
            (root / "node_modules").mkdir()
            (root / "node_modules" / "b.js").write_text("write_it", encoding="utf-8")
            for task in ('search for "write_it" in src', 'search for "WRITE_IT"', 'search for "a|b" in src/a.py'):
                with self.subTest(task):
                    out = self.run_task(task, root).output
                    self.assertIn("a.py:2:", out)
                    self.assertNotIn("hidden", out)
                    self.assertNotIn("b.js", out)
            self.assertIn("No lines", self.run_task('search for "absent" in src', root).output)


if __name__ == "__main__":
    unittest.main()
