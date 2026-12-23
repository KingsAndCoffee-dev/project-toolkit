#!/usr/bin/env python3
"""LINK CHECK: verify local Markdown links point to existing files.

    python3 tools/link_check.py [--root .]

Stdlib only. Skips http(s), mailto, and #anchor-only links.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

SKIP = {".git", "node_modules", "__pycache__", ".venv", ".toolkit"}
LINK = re.compile(r"\[[^\]]+\]\(([^)\s]+)\)")

def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    args = ap.parse_args(argv)
    broken = []
    for dp, dn, fn in os.walk(args.root):
        dn[:] = [d for d in dn if d not in SKIP]
        for f in sorted(fn):
            if not f.endswith(".md"):
                continue
            p = Path(dp) / f
            text = p.read_text(encoding="utf-8", errors="ignore")
            for m in LINK.finditer(text):
                href = m.group(1).split("#", 1)[0]
                if not href or href.startswith(("http://", "https://", "mailto:", "file://")):
                    continue
                if not (p.parent / href).exists():
                    broken.append(f"{p.relative_to(args.root)} -> {href}")
    for b in broken:
        print(f"FAIL  {b}")
    print(f"Status: {'fail' if broken else 'pass'}: {len(broken)} broken link(s)")
    return 1 if broken else 0

if __name__ == "__main__":
    raise SystemExit(main())
