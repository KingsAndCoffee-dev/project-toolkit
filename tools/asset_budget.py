#!/usr/bin/env python3
"""ASSET BUDGET: check image, font, and SVG file sizes against a byte budget.

    python3 tools/asset_budget.py [--root .] [--max-kb 500]

Stdlib only.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

SKIP = {".git", "node_modules", "__pycache__", ".venv", ".toolkit"}
EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".woff", ".woff2", ".ttf"}

def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--max-kb", type=int, default=500)
    args = ap.parse_args(argv)
    limit = args.max_kb * 1024
    over = []
    for dp, dn, fn in os.walk(args.root):
        dn[:] = [d for d in dn if d not in SKIP]
        for f in sorted(fn):
            p = Path(dp) / f
            if p.suffix.lower() in EXTS:
                sz = p.stat().st_size
                if sz > limit:
                    over.append(f"{p.relative_to(args.root)}: {sz // 1024}KB (> {args.max_kb}KB)")
    for o in over:
        print(f"FAIL  {o}")
    print(f"Status: {'fail' if over else 'pass'}: {len(over)} oversized asset(s)")
    return 1 if over else 0

if __name__ == "__main__":
    raise SystemExit(main())
