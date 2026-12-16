"""THE COURT: advisory by default, humans choose, cost is logged and capped."""
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import TOOLS, write  # noqa: E402
import subprocess  # noqa: E402

FAKE = """#!{py}
import json, sys
prompt = sys.stdin.read() + " ".join(sys.argv[1:])
open({log!r}, "a").write("{name}\\n")
if "List at most 15 rules" in prompt:
    print(json.dumps([{{"rule": "Always run the tests.", "category": "work", "source": "CLAUDE.md", "why": "w"}},
                      {{"rule": "Never push without a person's ok.", "category": "safety", "source": "CLAUDE.md", "why": "w"}}]))
else:
    print(json.dumps([{{"id": "S1", "vote": "ADD", "reason": "good"}}, {{"id": "S2", "vote": "ADD", "reason": "good"}}]))
"""


@unittest.skipIf(os.name == "nt", "uses fake CLIs with shebangs")
class RulesCourtTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.calls = self.root / "calls.log"
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        for name in ("claude", "agy"):
            path = bin_dir / name
            path.write_text(FAKE.format(py=sys.executable, log=str(self.calls), name=name), encoding="utf-8")
            path.chmod(path.stat().st_mode | stat.S_IEXEC)
        self.env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
        write(self.root, "AI-RULES.md", "# Rules\n- Short replies.\n")
        write(self.root, "CLAUDE.md", "- Always run the tests.\n")

    def court(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(TOOLS / "rules_court.py"), *args], cwd=self.root, env=self.env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")

    def rules(self) -> str:
        return (self.root / "AI-RULES.md").read_text(encoding="utf-8")

    def test_default_run_never_touches_the_rules_file(self) -> None:
        before = self.rules()
        done = self.court("--quorum", "2")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self.rules(), before)
        report = (self.root / ".toolkit/rules-court/suggestions.md").read_text(encoding="utf-8")
        self.assertIn("S1: APPROVED", report)
        self.assertIn("nothing was added", done.stdout)

    def test_a_person_chooses_what_to_add_and_a_backup_is_kept(self) -> None:
        self.court("--quorum", "2")
        done = self.court("--approve", "S1")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("Always run the tests.", self.rules())
        self.assertNotIn("Never push without", self.rules())
        self.assertTrue(list((self.root / ".toolkit/rules-court/backups").glob("*/AI-RULES.md")))

    def test_a_person_may_add_a_safety_rule_that_needs_human_review(self) -> None:
        self.court("--quorum", "2")
        report = (self.root / ".toolkit/rules-court/suggestions.md").read_text(encoding="utf-8")
        self.assertIn("S2: NEEDS HUMAN REVIEW", report)
        self.court("--approve", "S2")
        self.assertIn("Never push without", self.rules())

    def test_max_reviewers_caps_cost_and_everything_is_logged(self) -> None:
        self.court("--quorum", "1", "--max-reviewers", "1")
        calls = self.calls.read_text(encoding="utf-8").split()
        self.assertEqual(calls.count("claude"), 2)  # harvest + one review
        self.assertNotIn("agy", calls)
        row = json.loads((self.root / ".toolkit/rules-court/log.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(row["reviewers"], ["Claude"])
        self.assertGreater(row["prompt_chars"], 0)

    def test_auto_apply_keeps_the_old_behaviour_but_only_for_non_risky_rules(self) -> None:
        self.court("--quorum", "2", "--auto-apply")
        self.assertIn("Always run the tests.", self.rules())
        self.assertNotIn("Never push without", self.rules())


if __name__ == "__main__":
    unittest.main()
