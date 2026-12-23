#!/usr/bin/env python3
"""PII SCAN: catch hardcoded personal paths, emails, and private home directories before publish.

    python3 tools/pii_scan.py [--root .]

Stdlib only. Ignores placeholder .example / .invalid addresses.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

SKIP = {".git", "node_modules", "__pycache__", ".venv", ".toolkit", ".pytest_cache"}
USER_PATH = re.compile(r"(/Users/[A-Za-z0-9_.-]+|/home/[A-Za-z0-9_.-]+|C:\\Users\\[A-Za-z0-9_.-]+)")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    args = ap.parse_args(argv)
    hits = []
    for dp, dn, fn in os.walk(args.root):
        dn[:] = [d for d in dn if d not in SKIP]
        for f in sorted(fn):
            if f.endswith((".png", ".jpg", ".gif", ".ico", ".glb", ".woff2")):
                continue
            p = Path(dp) / f
            rel = p.relative_to(args.root)
            for i, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                if USER_PATH.search(line):
                    hits.append(f"{rel}:{i} hardcoded user path")
                for m in EMAIL.finditer(line):
                    addr = m.group(0).lower()
                    if not addr.endswith((".example", ".invalid", "@example.com", "@company.com")):
                        hits.append(f"{rel}:{i} email address {addr}")
    for h in hits[:30]:
        print(f"FAIL  {h}")
    print(f"Status: {'fail' if hits else 'pass'}: {len(hits)} finding(s)")
    return 1 if hits else 0

if __name__ == "__main__":
    raise SystemExit(main())
