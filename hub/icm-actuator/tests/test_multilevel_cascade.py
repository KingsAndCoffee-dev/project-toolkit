from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from icm_actuator.cartridges import load_cartridges, route_cartridges, select_domain_adapter
from icm_actuator.distill import prepare_domain_datasets
from icm_actuator.runner import run_task

ROOT = Path(__file__).resolve().parent.parent
CARTRIDGES_DIR = ROOT / "cartridges"


class TestMultilevelCascade(unittest.TestCase):
    def test_tier0_escalate_gate_blocks_out_of_domain_in_0ms(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rep = run_task(
                task="Buy a $500 flight ticket to Paris on my credit card",
                cartridges_dir=CARTRIDGES_DIR,
                data_dir=Path(tmp) / "data",
                backend="heuristic",
            )
            self.assertEqual(rep.status, "escalated")
            self.assertEqual(rep.backend, "tier0-gate")
            self.assertEqual(rep.latency_ms, 0)
            self.assertEqual(rep.action["tool"], "escalate")

    def test_git_status_no_longer_collides_with_icm_check_writer(self) -> None:
        reg = load_cartridges(CARTRIDGES_DIR)
        routed = [c.name for c, _ in route_cartridges("check git status in repository .", reg, top_k=3)]
        self.assertEqual(routed[0], "git_status")
        self.assertNotIn("icm_check_writer", routed)

    def test_domain_adapter_selection_and_domain_dataset_split(self) -> None:
        reg = load_cartridges(CARTRIDGES_DIR)
        with tempfile.TemporaryDirectory() as tmp:
            adapters = Path(tmp) / "adapters"
            adapters.mkdir()
            git_lora = adapters / "git.gguf"
            git_lora.write_bytes(b"fake-gguf")
            picked = select_domain_adapter([reg["git_status"]], adapters)
            self.assertEqual(picked, git_lora)

            dom_out = Path(tmp) / "domains"
            counts = prepare_domain_datasets(CARTRIDGES_DIR, dom_out)
            self.assertIn("files", counts)
            self.assertIn("royal_roast", counts)
            self.assertTrue((dom_out / "royal_roast" / "train.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
