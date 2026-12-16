#!/usr/bin/env python3
"""DEAD FILES: find empty directories and zero-byte files in a project.

    python3 tools/dead_files.py [--root .]

Stdlib only.
"""
from __future__ import annotations
import argparse, os, sys
from pathlib import Path

SKIP = {".git", "node_modules", "__pycache__", ".venv", ".toolkit", ".pytest_cache"}

def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    args = ap.parse_args(argv)
    found = []
    for dp, dn, fn in os.walk(args.root):
        dn[:] = [d for d in dn if d not in SKIP]
        if not dn and not fn and Path(dp) != args.root:
            found.append(f"EMPTY_DIR   {Path(dp).relative_to(args.root)}")
        for f in fn:
            p = Path(dp) / f
            if p.name != "__init__.py" and p.stat().st_size == 0:
                found.append(f"EMPTY_FILE  {p.relative_to(args.root)}")
    for item in found:
        print(item)
    print(f"Status: {'fail' if found else 'pass'}: {len(found)} dead item(s)")
    return 1 if found else 0

if __name__ == "__main__":
    raise SystemExit(main())
