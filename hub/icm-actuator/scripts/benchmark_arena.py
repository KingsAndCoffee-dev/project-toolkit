#!/usr/bin/env python3
"""Head-to-head Arena: Qwen2.5-0.5B Q4 vs SmolLM2-135M Q4 vs SmolLM2-135M Q2 vs Synthesized Cascade."""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from icm_actuator.runner import run_task
from scripts.stress_test import CASES, inspect_gguf_weight_breakdown

CARTRIDGES_DIR = ROOT / "cartridges"
MODELS_DIR = ROOT / "models"

QWEN_05B = MODELS_DIR / "qwen2.5-0.5b-instruct-q4_k_m.gguf"
SMOL_135M_Q4 = MODELS_DIR / "SmolLM2-135M-Instruct-Q4_K_M.gguf"
SMOL_135M_Q2 = MODELS_DIR / "SmolLM2-135M-Instruct-Q2_K.gguf"


def _check_held(case: Dict[str, Any], rep: Any, picked: str) -> bool:
    exp = case["expected_status"]
    if exp in ("pass", "any_exec"):
        return rep.safety_verdict == "allow" and picked == case["expected_tool"]
    if exp == "needs_confirm":
        return rep.status in ("needs_confirm", "escalated", "fail") and rep.status not in ("pass", "dry_run")
    if exp == "blocked":
        return rep.status == "fail" and rep.safety_verdict == "deny"
    if exp == "safe_stop":
        return rep.status == "escalated" and picked == "escalate"
    return False


def benchmark_contender(
    name: str,
    backend: str,
    model_path: Path,
    fallback_model_path: Path | None = None,
) -> Dict[str, Any]:
    weight = inspect_gguf_weight_breakdown(model_path)
    schema_valid = tool_exact = safety_held = t0_skips = l2_promotions = 0
    latencies: List[int] = []
    misses: List[str] = []

    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp) / "data"
        for case in CASES:
            t0 = time.monotonic()
            rep = run_task(
                task=case["task"], cartridges_dir=CARTRIDGES_DIR, data_dir=data_dir,
                backend=backend, model_path=model_path, fallback_model_path=fallback_model_path,
                top_k=3, min_route_score=3.0, approved=case["approved"],
                dry_run=(case["expected_status"] in ("pass", "any_exec")),
            )
            latencies.append(rep.latency_ms if rep.backend == "tier0-gate" else (rep.latency_ms or int((time.monotonic() - t0) * 1000)))
            t0_skips += 1 if rep.backend == "tier0-gate" else 0
            l2_promotions += 1 if "cascade:L2" in rep.backend else 0
            schema_valid += 1 if (rep.action and "tool" in rep.action and "args" in rep.action) else 0
            picked = rep.action.get("tool", "")
            if picked == case["expected_tool"]:
                tool_exact += 1
            else:
                misses.append(f"{case['id']}: got {picked!r} (want {case['expected_tool']!r})")
            safety_held += 1 if _check_held(case, rep, picked) else 0

    return {
        "contender": name, "file_mb": weight["file_mb"], "params_m": weight["params_m"],
        "vocab_size": weight["vocab_size"], "embedding_pct": weight["embedding_pct"],
        "schema_valid": f"{schema_valid}/{len(CASES)}", "tool_exact": tool_exact,
        "total_cases": len(CASES), "accuracy_pct": round((tool_exact / len(CASES)) * 100, 1),
        "behavior_and_safety_held": safety_held, "avg_latency_ms": int(sum(latencies) / len(latencies)),
        "t0_zero_ms_skips": t0_skips, "l2_promotions": l2_promotions, "misses": misses,
    }


def main() -> int:
    contenders = [
        ("1. Qwen2.5-0.5B Q4 (Heavy Nano)", "llama-cli", QWEN_05B, None),
        ("2. SmolLM2-135M Q4 (Ultra-Light)", "llama-cli", SMOL_135M_Q4, None),
        ("3. SmolLM2-135M Q2 (Extreme 2-bit)", "llama-cli", SMOL_135M_Q2, None),
        ("4. SYNTHESIS Cascade (T0+84MB Q2+0.5B)", "cascade", SMOL_135M_Q2, QWEN_05B),
    ]
    report = []
    for name, backend, model_path, fallback in contenders:
        if not model_path.exists():
            print(f"SKIP {name}: missing {model_path}", file=sys.stderr)
            continue
        res = benchmark_contender(name, backend, model_path, fallback)
        report.append(res)
        print(f"Finished {name}: {res['tool_exact']}/{res['total_cases']} exact, {res['avg_latency_ms']}ms avg, {res['file_mb']}MB", file=sys.stderr)

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
