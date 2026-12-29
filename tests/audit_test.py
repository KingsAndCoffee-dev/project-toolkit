import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATE = Path(__file__).resolve().parents[1] / "tools/gate.py"


class AuditTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.step = dict(name="check", fast=True, run=["python3", "-c", "pass"])

    def gate(self, data, *args):
        (self.root / "gate.json").write_text(json.dumps(data))
        result = subprocess.run(
            [sys.executable, str(GATE), "--json", *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=12,
        )
        self.assertIn(result.returncode, [0, 1])
        return json.loads(result.stdout)

    def test_invalid(self):
        for data in [
            {},
            {"steps": []},
            {"steps": [self.step] * 2},
            {"steps": [dict(self.step, name="../bad")]},
            {"steps": [self.step], "profile": "app"},
            {"steps": [dict(self.step, timeout=-1)]},
        ]:
            self.assertEqual(self.gate(data)["status"], "fail")
            self.assertFalse(
                json.loads((self.root / ".toolkit/last-gate.json").read_text())[
                    "passed"
                ]
            )

    def test_parallel_timeout_and_barrier(self):
        steps = [
            dict(
                self.step,
                name=n,
                parallel="pair",
                timeout=3,
                run=[
                    "python3",
                    "-c",
                    f"import pathlib,time; pathlib.Path('{n}').touch()\nwhile not pathlib.Path('{other}').exists():time.sleep(.01)",
                ],
            )
            for n, other in [("one", "two"), ("two", "one")]
        ]
        steps.append(
            dict(
                self.step,
                timeout=0.1,
                run=["python3", "-c", "import time; time.sleep(10)"],
            )
        )
        result = self.gate(dict(steps=steps))
        self.assertEqual(
            [s["status"] for s in result["steps"]], ["pass", "pass", "fail"]
        )
        self.assertIn("Timed out", str(result))

    def test_cache(self):
        data = dict(steps=[dict(self.step, inputs=["source"])])
        source = self.root / "source"
        source.write_text("one")

        def hit(*args):
            return self.gate(data, *args)["steps"][0]["cached"]

        self.assertFalse(hit("--fast"))
        self.assertTrue(hit("--fast"))
        source.write_text("two")
        self.assertFalse(hit("--fast"))
        self.assertFalse(hit())
        self.assertFalse(hit("--fast", "--fresh"))

    def test_dashboard(self):
        folder = self.root / "bad&name"
        folder.mkdir()
        (folder / "gate.json").write_text('{"steps":[]}')
        self.gate(dict(steps=[self.step]), "--audit", str(self.root))
        report = (self.root / ".toolkit/health.html").read_text()
        self.assertIn("bad&amp;name", report)
        self.assertIn("Invalid gate", report)
