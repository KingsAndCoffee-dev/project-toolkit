from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dsm.codexmodel import pick


def _write_cache(home: pathlib.Path, content: object) -> pathlib.Path:
    cache_path = home / ".codex" / "models_cache.json"
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, str):
        cache_path.write_text(content, encoding="utf-8")
    else:
        cache_path.write_text(json.dumps(content), encoding="utf-8")
    return cache_path


class TestCodexModelPick(unittest.TestCase):
    def test_picks_newest_sol_by_numeric_version(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            _write_cache(
                home,
                {
                    "models": [
                        {"slug": "gpt-6.9-sol"},
                        {"slug": "gpt-6.10-sol"},
                        {"slug": "gpt-6.2-sol"},
                    ]
                },
            )
            self.assertEqual(pick(home), "gpt-6.10-sol")

    def test_picks_newest_sol_across_major_and_patch_versions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            _write_cache(
                home,
                {
                    "models": [
                        {"slug": "gpt-5.10-sol"},
                        {"slug": "gpt-6.1-sol"},
                        {"slug": "gpt-6.1.2-sol"},
                        {"slug": "gpt-6.1.10-sol"},
                    ]
                },
            )
            self.assertEqual(pick(home), "gpt-6.1.10-sol")

    def test_prefers_sol_over_newer_non_sol_gpt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            _write_cache(
                home,
                {
                    "models": [
                        {"slug": "gpt-9.0"},
                        {"slug": "gpt-6.1-sol"},
                    ]
                },
            )
            self.assertEqual(pick(home), "gpt-6.1-sol")

    def test_falls_back_to_first_gpt_when_no_sol(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            _write_cache(
                home,
                {
                    "models": [
                        {"slug": "claude-4"},
                        {"slug": "gpt-5.1"},
                        {"slug": "gpt-6.2"},
                    ]
                },
            )
            self.assertEqual(pick(home), "gpt-5.1")

    def test_returns_none_when_no_gpt_models(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            _write_cache(
                home,
                {
                    "models": [
                        {"slug": "o3"},
                        {"slug": "claude-4"},
                    ]
                },
            )
            self.assertIsNone(pick(home))

    def test_returns_none_when_cache_missing_and_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            self.assertIsNone(pick(home))
            self.assertEqual(list(home.rglob("*")), [])

    def test_returns_none_on_invalid_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            _write_cache(home, "{not valid json")
            self.assertIsNone(pick(home))

    def test_treats_unexpected_shapes_as_empty(self) -> None:
        bad_shapes: list[object] = [
            [],
            "gpt-6.1-sol",
            123,
            None,
            {},
            {"models": None},
            {"models": {}},
            {"models": "gpt-6.1-sol"},
            {"models": []},
            {"models": [123, None, {"name": "gpt-6.1-sol"}, {"slug": 99}, {"slug": ""}]},
        ]
        for shape in bad_shapes:
            with self.subTest(shape=shape):
                with tempfile.TemporaryDirectory() as tmp:
                    home = pathlib.Path(tmp)
                    _write_cache(home, shape)
                    self.assertIsNone(pick(home))

    def test_skips_malformed_entries_and_picks_valid_slug(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            _write_cache(
                home,
                {
                    "models": [
                        None,
                        42,
                        {"other": "gpt-9.9-sol"},
                        {"slug": 123},
                        {"slug": "gpt-6.1-sol"},
                    ]
                },
            )
            self.assertEqual(pick(home), "gpt-6.1-sol")

    def test_sol_version_with_suffix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            _write_cache(
                home,
                {
                    "models": [
                        {"slug": "gpt-6.1-mini-sol"},
                        {"slug": "gpt-6.1-sol"},
                    ]
                },
            )
            self.assertEqual(pick(home), "gpt-6.1-sol")

        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            _write_cache(
                home,
                {
                    "models": [
                        {"slug": "gpt-6.1-sol"},
                        {"slug": "gpt-6.2-mini-sol"},
                    ]
                },
            )
            self.assertEqual(pick(home), "gpt-6.2-mini-sol")

    def test_never_modifies_home_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            cache_path = _write_cache(home, {"models": [{"slug": "gpt-6.1-sol"}]})
            before_files = sorted(home.rglob("*"))
            before_bytes = cache_path.read_bytes()

            self.assertEqual(pick(home), "gpt-6.1-sol")

            self.assertEqual(sorted(home.rglob("*")), before_files)
            self.assertEqual(cache_path.read_bytes(), before_bytes)


if __name__ == "__main__":
    unittest.main()
