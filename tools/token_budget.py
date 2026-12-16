#!/usr/bin/env python3
"""TOKEN BUDGET: estimate token cost of AI instruction and context files.

    python3 tools/token_budget.py [PATH ...] [--max 4000]

Stdlib only. Exits 1 if total estimated tokens exceed --max.
"""
from __future__ import annotations
import argparse, sys
from pathlib import Path

DEFAULT_FILES = ("AGENTS.md", "CLAUDE.md", "GEMINI.md", "AI-RULES.md", "CONTEXT.md")

def estimate_tokens(text: str) -> int:
    return max(1, (len(text) + 3) // 4) if text else 0

def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", type=Path)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--max", type=int, default=8000, dest="limit")
    args = ap.parse_args(argv)
    targets = args.paths or [args.root / f for f in DEFAULT_FILES if (args.root / f).is_file()]
    total = 0
    for p in targets:
        if p.is_file():
            tok = estimate_tokens(p.read_text(encoding="utf-8", errors="ignore"))
            total += tok
            print(f"{tok:6d} tokens  {p}")
    over = total > args.limit
    print(f"Status: {'fail' if over else 'pass'}: {total} tokens (limit {args.limit})")
    return 1 if over else 0

if __name__ == "__main__":
    raise SystemExit(main())
