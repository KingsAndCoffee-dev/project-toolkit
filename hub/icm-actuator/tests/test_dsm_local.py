from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest import mock

from icm_actuator import engine
from icm_actuator.cartridges import load_cartridges
from icm_actuator.fastpath import match_tier0_fastpath

CARTRIDGES_DIR = Path(__file__).resolve().parent.parent / "cartridges"


class TestDsmLocal(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = load_cartridges(CARTRIDGES_DIR)

    def test_read_phrases_keep_the_file_name(self) -> None:
        cases = {
            "read the README.md file": "README.md",
            "show me the file local-ai/bridge.py": "local-ai/bridge.py",
            "read README.md please": "README.md",
            "cat Makefile": "Makefile",
        }
        for phrase, path in cases.items():
            with self.subTest(phrase=phrase):
                hit = match_tier0_fastpath(phrase, self.reg)
                self.assertEqual((hit["tool"], hit["args"]["path"]), ("file_read", path))

    def test_read_without_a_file_name_is_not_guessed(self) -> None:
        self.assertIsNone(match_tier0_fastpath("show me the file list", self.reg))

    def test_model_timeout_comes_from_environment(self) -> None:
        with mock.patch.dict(os.environ, {"ICM_LLM_TIMEOUT": "7"}):
            self.assertEqual(engine.llm_timeout(), 7.0)
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(engine.llm_timeout(), 90.0)


if __name__ == "__main__":
    unittest.main()
