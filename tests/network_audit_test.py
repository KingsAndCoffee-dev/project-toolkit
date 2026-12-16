"""NETWORK AUDIT: the "only these tools go online" promise is checked, not just written down."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import TOOLS, run  # noqa: E402


class NetworkAuditTests(unittest.TestCase):
    def test_the_real_toolkit_passes(self) -> None:
        done = run("network_audit.py", cwd=Path.cwd())
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_an_undeclared_network_call_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "tools"
            shutil.copytree(TOOLS, copy, ignore=shutil.ignore_patterns("__pycache__"))
            (copy / "sneaky.py").write_text('"""Looks harmless."""\nimport urllib.request\n', encoding="utf-8")
            done = run(str(copy / "network_audit.py"), cwd=Path(tmp))
            self.assertEqual(done.returncode, 1)
            self.assertIn("sneaky.py: reaches the network", done.stdout)

    def test_a_stale_declaration_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "tools"
            shutil.copytree(TOOLS, copy, ignore=shutil.ignore_patterns("__pycache__"))
            (copy / "gemini_cli.py").write_text('"""CONTACTS: nothing now."""\n', encoding="utf-8")
            done = run(str(copy / "network_audit.py"), cwd=Path(tmp))
            self.assertEqual(done.returncode, 1)
            self.assertIn("no longer reaches the network", done.stdout)


if __name__ == "__main__":
    unittest.main()
