#!/usr/bin/env python3
"""HANDOFF NOTE: generate a short AI/human handoff summary from git status and diff.

    python3 tools/handoff_note.py [--root .] [--out HANDOFF.md]

Stdlib only.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def git(root: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""

def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    branch = git(args.root, "rev-parse", "--abbrev-ref", "HEAD") or "(not a git repo)"
    status = git(args.root, "status", "--short") or "(clean)"
    stat = git(args.root, "diff", "--stat") or "(no unstaged diff)"
    note = f"# Handoff Note\n\n- **Branch:** `{branch}`\n\n## Changed Files\n```\n{status}\n```\n\n## Diff Summary\n```\n{stat}\n```\n"
    if args.out:
        with args.out.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(note)
        print(f"Status: pass: wrote {args.out}")
    else:
        print(note)
        print("Status: pass: handoff generated")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
