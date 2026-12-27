"""DESIGN LIBRARY: 4-layer standards reading, fallback, and path/skip checks."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import TOOLS, write

sys.path.insert(0, str(TOOLS))
import design_library  # noqa: E402


def run_cli(*args: str, env_lib: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["TOOLKIT_DESIGN"] = str(env_lib)
    return subprocess.run(
        [sys.executable, str(TOOLS / "design_library.py"), *args],
        capture_output=True,
        text=True,
        env=env,
    )


class DesignLibraryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.lib = Path(self.tmp.name) / "design"
        (self.lib / "profiles").mkdir(parents=True)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_read_taste_four_layer_and_fallback(self) -> None:
        write(self.lib, "TASTE-PROFILE.md", "legacy taste content")
        self.assertEqual(design_library.read_taste(self.lib), "legacy taste content")

        write(self.lib, "standards/taste.md", "taste rule one")
        write(self.lib, "standards/anti-slop.md", "no slop")
        joined = design_library.read_taste(self.lib)
        self.assertIn("taste rule one", joined)
        self.assertIn("no slop", joined)
        self.assertNotIn("legacy taste content", joined)

    def test_list_and_brief_report_nonzero_taste_tokens(self) -> None:
        write(self.lib, "standards/taste.md", "Warm dark coffee suite aesthetic with clear hierarchy.")
        write(self.lib, "profiles/demo/PROFILE.md", "# Demo\n`#140F0C` background.\n")

        listed = run_cli("list", env_lib=self.lib)
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertNotIn("~0 tokens", listed.stdout)
        self.assertIn("Status: pass: 1 project profile(s)", listed.stdout)

        brief = run_cli("brief", "demo", env_lib=self.lib)
        self.assertEqual(brief.returncode, 0, brief.stderr)
        self.assertIn("Warm dark coffee suite aesthetic", brief.stdout)
        self.assertIn("# Demo", brief.stdout)

    def test_check_skips_ignored_dirs_and_allows_external_tools(self) -> None:
        write(self.lib, "AGENTS.md", "Run `~/Developer/project-toolkit/tools/tree_check.py`.\n")
        write(self.lib, ".toolkit/report.md", "Points at `tools/not_real.py`.\n")
        write(self.lib, "box-import/old.md", "Points at `tools/not_real.py`.\n")

        problems = design_library.check(self.lib, None)
        bad = [text for level, text in problems if level == "bad"]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
