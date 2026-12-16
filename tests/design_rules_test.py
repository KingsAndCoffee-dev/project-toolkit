"""DESIGN RULES: the source checker flags the rules it claims to, and never raises its own baseline."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import TOOLS, write  # noqa: E402


def run(*args: str, cwd: Path):
    return subprocess.run([sys.executable, str(TOOLS / "design_rules.py"), *args], capture_output=True, text=True, cwd=cwd)


BAD = ".a{border-radius:999px;color:#fff;background:linear-gradient(red,blue);font-family:Comic Sans}\n.b{animation:spin 1s}\n"
TSX = 'export const X = () => <input type="checkbox" />; // supercharge\nconst s = "supercharge your day";\n'


class Rules(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        write(self.root, "src/a.css", BAD)
        write(self.root, "src/b.tsx", TSX)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def counts(self, out: str) -> dict:
        return {l.split("\t")[0]: int(l.split("\t")[1]) for l in out.splitlines() if len(l.split("\t")) == 2}

    def test_flags_each_rule(self) -> None:
        c = self.counts(run("src", cwd=self.root).stdout)
        for rule in ("RADIUS", "HARDCODED_COLOR", "GRADIENT", "FONT", "NATIVE_CHECKBOX", "REDUCED_MOTION", "MARKETING_COPY"):
            self.assertGreaterEqual(c[rule], 1, rule)

    def test_extra_font_is_allowed(self) -> None:
        c = self.counts(run("src", "--font", "comic sans", cwd=self.root).stdout)
        self.assertEqual(c["FONT"], 0)

    def test_baseline_blocks_new_findings_and_update_never_raises(self) -> None:
        b = str(self.root / "base.json")
        self.assertEqual(run("src", "--baseline", b, "--update", cwd=self.root).returncode, 0)
        self.assertEqual(run("src", "--baseline", b, cwd=self.root).returncode, 0)
        write(self.root, "src/c.css", ".c{border-radius:999px}\n")
        self.assertEqual(run("src", "--baseline", b, cwd=self.root).returncode, 1)
        refused = run("src", "--baseline", b, "--update", cwd=self.root)
        self.assertEqual(refused.returncode, 1)
        self.assertEqual(json.loads(Path(b).read_text())["RADIUS"], 1)


if __name__ == "__main__":
    unittest.main()
