#!/usr/bin/env python3
"""Single-command verifier for ICM lint, Stage 01-06 checks, and full test suite."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from icm_actuator.cartridges import load_cartridges
from icm_actuator.icm_stage import lint_icm_markdown, write_check_file


def check_icm_line_limits() -> list[str]:
    icm_docs = [
        ROOT / "AGENTS.md", ROOT / "CONTEXT.md", ROOT / "_shared" / "plan.md",
        ROOT / "01-spec" / "STAGE.md", ROOT / "02-engine" / "STAGE.md",
        ROOT / "03-runner" / "STAGE.md", ROOT / "04-distill" / "STAGE.md",
        ROOT / "05-multilevel" / "STAGE.md", ROOT / "06-soak" / "STAGE.md",
    ]
    errors: list[str] = []
    for doc in icm_docs:
        for line_no, count, text in lint_icm_markdown(doc, max_words=15):
            errors.append(f"{doc.relative_to(ROOT)}:{line_no} has {count} words (>15): {text}")
    return errors


def check_stage_01() -> bool:
    details = []
    for name in ("cartridge.schema.json", "action.schema.json"):
        json.loads((ROOT / "01-spec" / "schemas" / name).read_text(encoding="utf-8"))
        details.append(f"Schema {name} parsed cleanly.")
    reg = load_cartridges(ROOT / "cartridges")
    details.append(f"Validated {len(reg)} starter cartridges.")
    write_check_file(ROOT / "01-spec", "pass", f"Schemas and {len(reg)} cartridges validated.", details)
    for d in details:
        print("PASS:", d)
    return True


def run_stage_tests(stage: str, label: str, modules: list[str], detail_ok: str) -> bool:
    print(f"\n== {label} ==")
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for mod in modules:
        suite.addTests(loader.loadTestsFromName(mod))
    res = unittest.TextTestRunner(verbosity=2).run(suite)
    ok = res.wasSuccessful()
    write_check_file(ROOT / stage, "pass" if ok else "fail", f"{label} ran {res.testsRun} tests.", [detail_ok if ok else "Tests failed."])
    return ok


def main() -> int:
    print("== 1. ICM <=15-word markdown lint ==")
    lint_errors = check_icm_line_limits()
    if lint_errors:
        for err in lint_errors:
            print("FAIL:", err)
        return 1
    print("PASS: All ICM markdown lines are <= 15 words.\n== 2. Stage 01 Spec & Cartridges ==")
    check_stage_01()

    stages = [
        ("02-engine", "3. Stage 02 Engine & Grammar Tests", ["tests.test_grammar_and_engine"], "Dynamic JSON Schema and GBNF checks passed."),
        ("03-runner", "4. Stage 03 Runner, Router & Safety Tests", ["tests.test_cartridges_and_router", "tests.test_safety_gate", "tests.test_runner_e2e", "tests.test_loop_reasoning", "tests.test_high_quick_improvements", "tests.test_eight_improvements", "tests.test_real_usage_phrases"], "All 4-tier and loop reasoning checks passed."),
        ("04-distill", "5. Stage 04 Distill & Custom Cartridges Tests", ["tests.test_distill_and_templates"], "MLX LoRA dataset prep and custom cartridges passed."),
        ("05-multilevel", "6. Stage 05 Multilevel ICM & Cascade Tests", ["tests.test_multilevel_cascade"], "Tier 0 gate and domain LoRA routing passed."),
        ("06-soak", "7. Stage 06 Strict Zero-False-Positive Soak Tests", ["tests.test_soak_strict", "tests.test_startup_preflight"], "Mocks, placeholders, and startup preflight verified."),
    ]
    for stage, label, mods, ok_msg in stages:
        if not run_stage_tests(stage, label, mods, ok_msg):
            return 1
    print("\nALL STAGES PASSED (01-spec through 06-soak).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
