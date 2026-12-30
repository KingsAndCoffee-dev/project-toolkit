from __future__ import annotations

import json
import unittest
from pathlib import Path

from icm_actuator.cartridges import load_cartridges, route_cartridges
from icm_actuator.engine import _extract_json_object, build_user_prompt
from icm_actuator.grammar import build_action_gbnf, build_action_json_schema, validate_action

ROOT = Path(__file__).resolve().parent.parent
CARTRIDGES_DIR = ROOT / "cartridges"


class TestGrammarAndEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = load_cartridges(CARTRIDGES_DIR)

    def test_dynamic_json_schema_locks_tools_and_includes_escalate(self) -> None:
        matched = [c for c, _ in route_cartridges("list files in .", self.reg, top_k=3)]
        schema = build_action_json_schema(matched)
        self.assertIn("oneOf", schema)
        tool_consts = [branch["properties"]["tool"]["const"] for branch in schema["oneOf"]]
        self.assertEqual(len(tool_consts), 4)  # 3 matched + escalate
        self.assertIn("file_list", tool_consts)
        self.assertIn("escalate", tool_consts)

    def test_gbnf_contains_only_routed_tools_and_escalate(self) -> None:
        matched = [self.reg["file_list"], self.reg["file_read"]]
        gbnf = build_action_gbnf(matched)
        self.assertIn('\\"file_list\\"', gbnf)
        self.assertIn('\\"file_read\\"', gbnf)
        self.assertIn('\\"escalate\\"', gbnf)
        self.assertNotIn('\\"shell_run\\"', gbnf)

    def test_validate_action_blocks_hallucinated_tool_and_bad_args(self) -> None:
        allowed = {"file_list": self.reg["file_list"]}
        bad_tool = {"tool": "nuke_everything", "args": {}, "risk": "safe", "reason": "nope"}
        self.assertTrue(validate_action(bad_tool, allowed))

        missing_req = {"tool": "file_list", "args": {}, "risk": "safe", "reason": "missing path"}
        self.assertTrue(validate_action(missing_req, allowed))

        wrong_type = {"tool": "file_list", "args": {"path": ".", "max_entries": "ten"}, "risk": "safe", "reason": "bad int"}
        self.assertTrue(validate_action(wrong_type, allowed))

        good = {"tool": "file_list", "args": {"path": "."}, "risk": "safe", "reason": "list current dir"}
        self.assertEqual(validate_action(good, allowed), [])

    def test_extract_json_strips_think_block(self) -> None:
        raw = '<think>reasoning here</think>\n{"tool":"file_list","args":{"path":"."},"risk":"safe","reason":"list"}'
        parsed = _extract_json_object(raw)
        self.assertEqual(parsed["tool"], "file_list")

    def test_prompt_stays_compact(self) -> None:
        matched = [self.reg["file_list"], self.reg["file_read"], self.reg["git_status"]]
        prompt = build_user_prompt("list files in .", matched)
        self.assertLess(len(prompt), 1200)
        self.assertIn("escalate", prompt)


if __name__ == "__main__":
    unittest.main()
