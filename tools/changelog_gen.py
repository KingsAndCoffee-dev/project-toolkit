#!/usr/bin/env python3
"""CHANGELOG GEN: draft a Markdown changelog section from recent git commits.

    python3 tools/changelog_gen.py [--root .] [--limit 20]

Stdlib only.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--limit", type=int, default=20)
    args = ap.parse_args(argv)
    r = subprocess.run(["git", "-C", str(args.root), "log", f"-n{args.limit}", "--pretty=format:%s"], capture_output=True, text=True)
    if r.returncode != 0:
        print("Status: fail: not a git repository")
        return 1
    lines = [l.strip() for l in r.stdout.splitlines() if l.strip()]
    print("## Unreleased\n")
    for l in lines:
        print(f"- {l}")
    print(f"\nStatus: pass: {len(lines)} commit(s)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
