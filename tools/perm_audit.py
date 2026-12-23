#!/usr/bin/env python3
"""PERM AUDIT: flag world-writable files (0o777 / o+w) in a project tree.

    python3 tools/perm_audit.py [--root .]

Stdlib only.
"""
from __future__ import annotations

import argparse
import os
import stat
import sys
from pathlib import Path

SKIP = {".git", "node_modules", "__pycache__", ".venv", ".toolkit"}

def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    args = ap.parse_args(argv)
    if os.name == "nt":  # Windows has no owner/group/other bits; st_mode always looks o+w
        print("Status: pass: n/a on Windows (no POSIX permissions)")
        return 0
    bad = []
    for dp, dn, fn in os.walk(args.root):
        dn[:] = [d for d in dn if d not in SKIP]
        for f in sorted(fn):
            p = Path(dp) / f
            mode = p.stat().st_mode
            if mode & stat.S_IWOTH:
                bad.append(f"{p.relative_to(args.root)} mode {oct(stat.S_IMODE(mode))}")
    for b in bad:
        print(f"FAIL  {b}")
    print(f"Status: {'fail' if bad else 'pass'}: {len(bad)} world-writable file(s)")
    return 1 if bad else 0

if __name__ == "__main__":
    raise SystemExit(main())
