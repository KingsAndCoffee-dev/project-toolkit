import json
import tempfile
import unittest
from pathlib import Path

from dsm import local, setup


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class Setup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_update_is_waiting_until_staged(self):
        write(self.base / "root/orchestrator/dsm/a.py", "1")
        write(self.base / "root/orchestrator/run.py", "2")
        self.assertEqual(setup.waiting_update(self.base / "root", self.base / "app"), ["dsm/a.py", "run.py"])
        setup.stage(self.base / "root", self.base / "app")
        self.assertEqual(setup.waiting_update(self.base / "root", self.base / "app"), [])

    def test_rules_are_added_once_and_nothing_is_lost(self):
        md = write(self.base / ".claude/CLAUDE.md", "## Toolkit first (every chat)\nmine\n")
        rules = "## DSM is running on this computer\nhere\n\n## Toolkit first (every chat)\ntheirs\n"
        self.assertEqual(setup.add_rules(self.base, rules), ["DSM is running on this computer"])
        self.assertEqual(setup.add_rules(self.base, rules), [])
        self.assertIn("mine", md.read_text(encoding="utf-8"))
        self.assertNotIn("theirs", md.read_text(encoding="utf-8"))

    def test_check_names_what_is_not_hooked_up(self):
        items = {i["name"]: i for i in setup.check(self.base, self.base, self.base)}
        self.assertFalse(items["Prompt hooks"]["ok"])
        self.assertEqual(items["Prompt hooks"]["button"], "connect")

    def test_settings_are_clamped_and_claude_file_keeps_other_keys(self):
        self.assertEqual(local.save_prefs(self.base, {"num_ctx": 9_999_999, "x": 1})["num_ctx"], 65536)
        self.assertNotIn("num_gpu", local.options(self.base))
        path = write(self.base / ".claude/settings.json", json.dumps({"theme": "dark"}))
        self.assertEqual(local.set_claude_cap(self.base, 5), 100_000)
        local.set_claude_cap(self.base, "")
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"theme": "dark"})

    def test_models_on_disk_and_whether_they_fit(self):
        write(self.base / ".ollama/models/manifests/registry.ollama.ai/library/qwen3/8b",
              json.dumps({"layers": [{"size": 5_200_000_000}]}))
        self.assertEqual(local.installed(self.base), {"qwen3:8b": 5.2})
        self.assertEqual([local.fit(g, 8, 32) for g in (5.2, 18.6, 60)], ["fast", "slow", "no"])

    def test_chat_refuses_a_model_that_is_not_installed(self):
        with self.assertRaises(ValueError):
            local.chat(self.base, self.base, "ghost:1b", [])


if __name__ == "__main__":
    unittest.main()
