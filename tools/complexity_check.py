#!/usr/bin/env python3
"""COMPLEXITY CHECK: flag oversized source files and overly long functions.

    python3 tools/complexity_check.py [--root .] [--max-lines 400] [--max-func 80]

Stdlib only.
"""
from __future__ import annotations

import argparse
import ast
import os
import sys
from pathlib import Path

SKIP = {".git", "node_modules", "__pycache__", ".venv", ".toolkit"}

def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--max-lines", type=int, default=400)
    ap.add_argument("--max-func", type=int, default=80)
    args = ap.parse_args(argv)
    issues = []
    for dp, dn, fn in os.walk(args.root):
        dn[:] = [d for d in dn if d not in SKIP]
        for f in sorted(fn):
            if not f.endswith(".py"):
                continue
            p = Path(dp) / f
            rel = p.relative_to(args.root)
            text = p.read_text(encoding="utf-8", errors="ignore")
            nlines = len(text.splitlines())
            if nlines > args.max_lines:
                issues.append(f"{rel}: {nlines} lines (> {args.max_lines})")
            try:
                tree = ast.parse(text)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and hasattr(node, "end_lineno") and node.end_lineno:
                    flen = node.end_lineno - node.lineno + 1
                    if flen > args.max_func:
                        issues.append(f"{rel}:{node.lineno} {node.name}() is {flen} lines (> {args.max_func})")
    for i in issues:
        print(f"FAIL  {i}")
    print(f"Status: {'fail' if issues else 'pass'}: {len(issues)} issue(s)")
    return 1 if issues else 0

if __name__ == "__main__":
    raise SystemExit(main())
