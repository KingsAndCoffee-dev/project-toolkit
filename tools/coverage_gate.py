#!/usr/bin/env python3
"""COVERAGE GATE: fail if a coverage report JSON drops below a minimum percentage.

    python3 tools/coverage_gate.py coverage.json --min 80

Stdlib only. Supports coverage.py JSON (totals.percent_covered) or {"percent": N}.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("report", type=Path)
    ap.add_argument("--min", type=float, default=80.0, dest="minimum")
    args = ap.parse_args(argv)
    if not args.report.is_file():
        print(f"Status: fail: missing report {args.report}")
        return 1
    data = json.loads(args.report.read_text(encoding="utf-8"))
    pct = float(data.get("totals", {}).get("percent_covered", data.get("percent", 0.0)))
    ok = pct >= args.minimum
    print(f"Status: {'pass' if ok else 'fail'}: {pct:.1f}% (min {args.minimum:.1f}%)")
    return 0 if ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
