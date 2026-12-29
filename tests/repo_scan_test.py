"""Check repository and mobile build scans without touching user data."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCAN = Path(__file__).resolve().parents[1] / "tools" / "secret_scan.mjs"


@unittest.skipUnless(shutil.which("node"), "Node required for secret scanner")
class SourceScanTests(unittest.TestCase):
    def test_repo_and_build(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)

            def scan(expected, mode="--repo"):
                run = subprocess.run(["node", str(SCAN), mode], cwd=root, capture_output=True)
                self.assertEqual(run.returncode, expected)
                self.assertNotIn(b"z" * 40, run.stderr)

            (root / ".gitignore").write_text("output/\n")
            output = root / "output"
            output.mkdir()
            marker = "github_pat_" + "z" * 60
            (output / "bundle.hbc").write_bytes(b"\0" + marker.encode())
            scan(0)
            scan(1, "output")
            src = root / "source.ts"
            src.write_text(marker)
            scan(1)
            subprocess.run(["git", "add", "source.ts"], cwd=root, check=True)
            scan(1)
            src.write_text("export const ok = true")
            subprocess.run(["git", "add", "source.ts"], cwd=root, check=True)
            scan(0)
            (root / ".env").write_text("fixture only")
            scan(1)
