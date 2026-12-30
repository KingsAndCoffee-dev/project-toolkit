#!/usr/bin/env python3
"""Cross-OS entrypoint invoked by soak_bench to run N strict live runs across cartridges."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from icm_actuator.soak import run_soak_benchmark


def main() -> int:
    parser = argparse.ArgumentParser(description="Run strict zero-false-positive soak benchmark")
    parser.add_argument("--runs", type=int, default=1000)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--cpu-only", action="store_true")
    parser.add_argument("--no-server", action="store_true")
    parser.add_argument("--portable-only", action="store_true")
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--ctx", type=int, default=512)
    parser.add_argument("--min-score", type=float, default=3.0)
    parser.add_argument("--adv-pct", type=int, default=5)
    parser.add_argument("--backend", default="cascade")
    parser.add_argument("--l1-model", default=str(ROOT / "models" / "SmolLM2-135M-Instruct-Q2_K.gguf"))
    parser.add_argument("--l2-model", default=str(ROOT / "models" / "qwen2.5-0.5b-instruct-q4_k_m.gguf"))
    parser.add_argument("--tag", default="")
    args = parser.parse_args()

    l2 = Path(args.l2_model) if args.l2_model else None
    summary = run_soak_benchmark(
        project_root=ROOT,
        cartridges_dir=ROOT / "cartridges",
        data_dir=ROOT / "data",
        l1_model=Path(args.l1_model),
        l2_model=l2,
        total_runs=args.runs,
        workers=args.workers,
        use_warm_servers=not args.no_server,
        cpu_only=args.cpu_only,
        portable_only=args.portable_only,
        top_k=args.top_k,
        ctx_per_slot=args.ctx,
        min_route_score=args.min_score,
        adversarial_pct=args.adv_pct,
        backend=args.backend,
        tag=args.tag,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
