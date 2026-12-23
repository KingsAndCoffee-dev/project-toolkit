#!/usr/bin/env python3
"""SMOKE CHECK: run a fast command check and verify exit code and expected output.

    python3 tools/smoke_check.py --expect "ok" -- python3 -c "print('ok')"

Stdlib only.
"""
from __future__ import annotations

import argparse
import subprocess
import sys


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--expect", default="")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    args = ap.parse_args(argv)
    cmd = args.cmd[1:] if args.cmd and args.cmd[0] == "--" else args.cmd
    if not cmd:
        print("Status: fail: provide a command after --")
        return 1
    r = subprocess.run(cmd, capture_output=True, text=True)
    ok = r.returncode == 0 and (not args.expect or args.expect in (r.stdout + r.stderr))
    print(f"Status: {'pass' if ok else 'fail'}: exit {r.returncode}")
    return 0 if ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
