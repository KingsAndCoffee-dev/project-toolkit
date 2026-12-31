from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from icm_actuator.cartridges import load_cartridges, route_cartridges
from icm_actuator.distill import generate_seed_examples, prepare_distill_dataset, record_correction
from icm_actuator.executors import execute_cartridge

ROOT = Path(__file__).resolve().parent.parent
CARTRIDGES_DIR = ROOT / "cartridges"


class TestDistillAndTemplates(unittest.TestCase):
    def test_custom_project_cartridges_load_and_route(self) -> None:
        reg = load_cartridges(CARTRIDGES_DIR)
        for name in (
            "royal_roast_gate",
            "royal_roast_library",
            "ai_todo_read",
            "folder_map_lookup",
            "graphify_refresh",
            "python_verify",
        ):
            self.assertIn(name, reg)

        top_gate = [c.name for c, _ in route_cartridges("run royal roast gate precommit check", reg, top_k=3)]
        self.assertEqual(top_gate[0], "royal_roast_gate")

        top_todo = [c.name for c, _ in route_cartridges("read open tasks in ai-todo", reg, top_k=3)]
        self.assertEqual(top_todo[0], "ai_todo_read")

        top_map = [c.name for c, _ in route_cartridges("search folder-map for example project copy", reg, top_k=3)]
        self.assertEqual(top_map[0], "folder_map_lookup")

    def test_template_cmd_executor_runs_safely_without_shell(self) -> None:
        reg = load_cartridges(CARTRIDGES_DIR)
        res = execute_cartridge(
            reg["python_verify"],
            {"script": "-c", "cwd": str(ROOT)},
        )
        # Missing code argument for -c fails cleanly without throwing
        self.assertFalse(res.ok)

    def test_distill_seed_and_dataset_preparation(self) -> None:
        seeds = generate_seed_examples(CARTRIDGES_DIR)
        self.assertGreaterEqual(len(seeds), 30)
        for ex in seeds:
            msgs = ex["messages"]
            self.assertEqual([m["role"] for m in msgs], ["system", "user", "assistant"])
            parsed = json.loads(msgs[2]["content"])
            self.assertIn("tool", parsed)

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            out_dir = Path(tmp) / "distill"
            record_correction(
                data_dir=data_dir,
                cartridges_dir=CARTRIDGES_DIR,
                task="list files in ./cartridges",
                action={
                    "tool": "file_list",
                    "args": {"path": "./cartridges"},
                    "risk": "safe",
                    "reason": "List cartridges directory.",
                },
            )
            stats = prepare_distill_dataset(
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=data_dir,
                out_dir=out_dir,
                include_seeds=True,
            )
            self.assertEqual(stats.flywheel_corrected_count, 1)
            self.assertGreater(stats.train_count, 20)
            self.assertGreater(stats.valid_count, 0)
            self.assertTrue(Path(stats.train_path).exists())
            self.assertTrue(Path(stats.valid_path).exists())


if __name__ == "__main__":
    unittest.main()
