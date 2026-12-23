#!/usr/bin/env python3
"""COMMIT MSG CHECK: validate commit messages against conventional style.

    python3 tools/commit_msg_check.py "feat: add settings panel"
    python3 tools/commit_msg_check.py --file .git/COMMIT_EDITMSG

Stdlib only.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PAT = re.compile(r"^(feat|fix|docs|chore|refactor|test|ci|build|perf|style)(\([a-z0-9_.-]+\))?!?: .{3,72}$")

def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("message", nargs="?")
    ap.add_argument("--file", type=Path)
    args = ap.parse_args(argv)
    msg = args.file.read_text(encoding="utf-8").splitlines()[0].strip() if args.file else (args.message or "").strip()
    if PAT.match(msg):
        print("Status: pass: valid commit message")
        return 0
    print(f"Status: fail: invalid commit message: {msg!r}")
    return 1

if __name__ == "__main__":
    raise SystemExit(main())
