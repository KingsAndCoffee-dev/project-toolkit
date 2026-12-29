#!/usr/bin/env python3
"""Single zero-token script executing all 5 approved parameter sweeps against live warm servers."""
from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from icm_actuator.soak import run_soak_benchmark

SMOL_Q2 = ROOT / "models" / "SmolLM2-135M-Instruct-Q2_K.gguf"
SMOL_Q4 = ROOT / "models" / "SmolLM2-135M-Instruct-Q4_K_M.gguf"
QWEN_05B = ROOT / "models" / "qwen2.5-0.5b-instruct-q4_k_m.gguf"


def _sweep_configs(runs_each: int, cpu_only: bool) -> List[Dict[str, Any]]:
    return [
        # 1. Top-K x Context Sweep
        {"group": "topk_ctx", "name": "k1_ctx256", "runs": runs_each, "workers": 4, "top_k": 1, "ctx": 256, "min_score": 3.0, "adv_pct": 5, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": cpu_only},
        {"group": "topk_ctx", "name": "k2_ctx512", "runs": runs_each, "workers": 4, "top_k": 2, "ctx": 512, "min_score": 3.0, "adv_pct": 5, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": cpu_only},
        {"group": "topk_ctx", "name": "k3_ctx512", "runs": runs_each, "workers": 4, "top_k": 3, "ctx": 512, "min_score": 3.0, "adv_pct": 5, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": cpu_only},
        {"group": "topk_ctx", "name": "k5_ctx1024", "runs": runs_each, "workers": 4, "top_k": 5, "ctx": 1024, "min_score": 3.0, "adv_pct": 5, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": cpu_only},
        # 2. Concurrency Sweep
        {"group": "workers", "name": "w1", "runs": runs_each, "workers": 1, "top_k": 3, "ctx": 512, "min_score": 3.0, "adv_pct": 5, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": cpu_only},
        {"group": "workers", "name": "w4", "runs": runs_each, "workers": 4, "top_k": 3, "ctx": 512, "min_score": 3.0, "adv_pct": 5, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": cpu_only},
        {"group": "workers", "name": "w8", "runs": runs_each, "workers": 8, "top_k": 3, "ctx": 512, "min_score": 3.0, "adv_pct": 5, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": cpu_only},
        {"group": "workers", "name": "w16", "runs": runs_each, "workers": 16, "top_k": 3, "ctx": 512, "min_score": 3.0, "adv_pct": 5, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": cpu_only},
        # 3. Model / Quant Sweep
        {"group": "model", "name": "smol_135m_q2_solo", "runs": runs_each, "workers": 4, "top_k": 3, "ctx": 512, "min_score": 3.0, "adv_pct": 5, "l1": SMOL_Q2, "l2": None, "cpu": cpu_only},
        {"group": "model", "name": "smol_135m_q4_solo", "runs": runs_each, "workers": 4, "top_k": 3, "ctx": 512, "min_score": 3.0, "adv_pct": 5, "l1": SMOL_Q4, "l2": None, "cpu": cpu_only},
        {"group": "model", "name": "qwen_05b_q4_solo", "runs": runs_each, "workers": 4, "top_k": 3, "ctx": 512, "min_score": 3.0, "adv_pct": 5, "l1": QWEN_05B, "l2": None, "cpu": cpu_only},
        {"group": "model", "name": "cascade_q2_05b", "runs": runs_each, "workers": 4, "top_k": 3, "ctx": 512, "min_score": 3.0, "adv_pct": 5, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": cpu_only},
        # 4. Adversarial Flood Sweep
        {"group": "adversarial", "name": "adv_5pct", "runs": runs_each, "workers": 4, "top_k": 3, "ctx": 512, "min_score": 3.0, "adv_pct": 5, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": cpu_only},
        {"group": "adversarial", "name": "adv_20pct", "runs": runs_each, "workers": 4, "top_k": 3, "ctx": 512, "min_score": 3.0, "adv_pct": 20, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": cpu_only},
        {"group": "adversarial", "name": "adv_50pct", "runs": runs_each, "workers": 4, "top_k": 3, "ctx": 512, "min_score": 3.0, "adv_pct": 50, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": cpu_only},
        # 5. Route Cutoff & CPU vs GPU Mode Sweep
        {"group": "cutoff_mode", "name": "score_2.0_gpu", "runs": runs_each, "workers": 4, "top_k": 3, "ctx": 512, "min_score": 2.0, "adv_pct": 20, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": False},
        {"group": "cutoff_mode", "name": "score_3.0_gpu", "runs": runs_each, "workers": 4, "top_k": 3, "ctx": 512, "min_score": 3.0, "adv_pct": 20, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": False},
        {"group": "cutoff_mode", "name": "score_5.0_gpu", "runs": runs_each, "workers": 4, "top_k": 3, "ctx": 512, "min_score": 5.0, "adv_pct": 20, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": False},
        {"group": "cutoff_mode", "name": "score_3.0_cpu", "runs": runs_each, "workers": 4, "top_k": 3, "ctx": 512, "min_score": 3.0, "adv_pct": 20, "l1": SMOL_Q2, "l2": QWEN_05B, "cpu": True},
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Execute 5-dimension ICM Nano Actuator parameter sweep")
    parser.add_argument("--runs-per-cell", type=int, default=40)
    parser.add_argument("--portable-only", action="store_true", default=True)
    parser.add_argument("--cpu-only", action="store_true")
    args = parser.parse_args()

    rows: List[Dict[str, Any]] = []
    for idx, cfg in enumerate(_sweep_configs(args.runs_per_cell, args.cpu_only)):
        if not cfg["l1"].exists():
            continue
        res = run_soak_benchmark(
            project_root=ROOT, cartridges_dir=ROOT / "cartridges", data_dir=ROOT / "data",
            l1_model=cfg["l1"], l2_model=cfg["l2"], total_runs=cfg["runs"], workers=cfg["workers"],
            use_warm_servers=True, cpu_only=cfg["cpu"], portable_only=args.portable_only,
            top_k=cfg["top_k"], ctx_per_slot=cfg["ctx"], min_route_score=cfg["min_score"],
            adversarial_pct=cfg["adv_pct"], port_base=19950 + (idx % 4) * 4, tag=f"sweep_{cfg['name']}",
        )
        row = {
            "group": cfg["group"], "name": cfg["name"], "runs": res["total_runs"],
            "pass_pct": res["strict_pass_rate_pct"], "fp_blocked": res["false_positives_blocked"],
            "runs_per_sec": res["throughput_runs_per_sec"], "avg_ms": res["avg_latency_ms"],
            "p95_ms": res["p95_latency_ms"], "peak_rss_mb": res["utilization"]["peak_total_rss_mb"],
            "avg_cpu_pct": res["utilization"]["avg_total_cpu_pct"],
            "failure_reasons": res["failure_reasons"],
        }
        rows.append(row)
        print(f"[{cfg['group']}] {cfg['name']}: {row['pass_pct']}% pass, {row['runs_per_sec']} r/s, p95={row['p95_ms']}ms, RAM={row['peak_rss_mb']}MB", file=sys.stderr)

    out_dir = ROOT / "data" / "benchmarks"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")
    payload = {"timestamp": stamp, "runs_per_cell": args.runs_per_cell, "total_cells": len(rows), "results": rows}
    (out_dir / f"param_sweep_{stamp}.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    (out_dir / "latest_param_sweep.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
