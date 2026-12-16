"""ROAST: findings, baseline ratchet, inline and file-level ignores, severity labels."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import run, write  # noqa: E402


class UiCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def roast(self, *args: str):
        return run("ui_check.py", "src", *args, cwd=self.root)

    def test_new_pill_fails_after_a_clean_baseline(self) -> None:
        write(self.root, "src/a.css", ".card { border-radius: 8px; }\n")
        self.assertEqual(self.roast().returncode, 0)
        write(self.root, "src/a.css", ".btn { border-radius: 9999px; }\n")
        self.assertEqual(self.roast().returncode, 1)

    def test_inline_ignore_silences_one_rule_or_all(self) -> None:
        write(self.root, "src/a.css", "/* roast-ignore: PILL */\n.btn { border-radius: 9999px; }\n"
                                      ".dot { border-radius: 9999px; } /* roast-ignore */\n")
        done = self.roast("--list")
        self.assertNotIn("PILL", done.stdout)
        write(self.root, "src/b.css", "/* roast-ignore: EMOJI */\n.btn { border-radius: 9999px; }\n")
        self.assertIn("PILL", self.roast("--list").stdout)

    def test_ignore_file_by_glob(self) -> None:
        write(self.root, "src/vendor/v.css", ".x { background: linear-gradient(red, blue); }\n")
        write(self.root, "src/own.css", ".y { background: linear-gradient(red, blue); }\n")
        write(self.root, ".toolkit/ui-ignore.json", json.dumps({"files": ["src/vendor/*"]}))
        out = self.roast("--list").stdout
        self.assertIn("own.css", out)
        self.assertNotIn("vendor", out)

    def test_findings_carry_severity(self) -> None:
        write(self.root, "src/a.css", "a { outline: none; }\n")
        out = self.roast("--list").stdout
        self.assertIn("HIGH\tFOCUS", out)
        self.assertIn("FOCUS (HIGH): 1", out)


if __name__ == "__main__":
    unittest.main()
