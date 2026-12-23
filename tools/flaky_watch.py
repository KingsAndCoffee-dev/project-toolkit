#!/usr/bin/env python3
"""FLAKY WATCH: re-run a test command N times to catch intermittent failures.

    python3 tools/flaky_watch.py --runs 3 -- python3 -m unittest

Stdlib only.
"""
from __future__ import annotations

import argparse
import subprocess
import sys


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    args = ap.parse_args(argv)
    cmd = args.cmd[1:] if args.cmd and args.cmd[0] == "--" else args.cmd
    if not cmd:
        print("Status: fail: provide a command after --")
        return 1
    fails = 0
    for i in range(1, args.runs + 1):
        r = subprocess.run(cmd, capture_output=True, text=True)
        ok = r.returncode == 0
        if not ok:
            fails += 1
        print(f"run {i}/{args.runs}: {'pass' if ok else 'FAIL'}")
    print(f"Status: {'fail' if fails else 'pass'}: {args.runs - fails}/{args.runs} passed")
    return 1 if fails else 0

if __name__ == "__main__":
    raise SystemExit(main())
