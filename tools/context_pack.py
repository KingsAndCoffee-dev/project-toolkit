#!/usr/bin/env python3
"""CONTEXT PACK: bundle selected files into one clean Markdown context block.

    python3 tools/context_pack.py FILE [FILE ...] [--max-bytes 60000]

Stdlib only. Useful for handing minimal context to an AI without bloat.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--max-bytes", type=int, default=60_000)
    args = ap.parse_args(argv)
    out, total = [], 0
    for p in args.files:
        if not p.is_file():
            print(f"Status: fail: missing file {p}", file=sys.stderr)
            return 1
        text = p.read_text(encoding="utf-8", errors="replace")
        total += len(text.encode("utf-8"))
        if total > args.max_bytes:
            print(f"Status: fail: pack exceeds {args.max_bytes} bytes at {p}", file=sys.stderr)
            return 1
        out.append(f"## {p}\n\n```\n{text.rstrip()}\n```\n")
    print("\n".join(out))
    print(f"Status: pass: packed {len(args.files)} file(s), {total} bytes")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
