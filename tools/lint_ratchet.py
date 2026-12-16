#!/usr/bin/env python3
"""ESLint may only improve: fail when any rule reports more than the recorded count.

    python3 path/to/lint_ratchet.py [folder] [--update] [--fix]

The first run records .toolkit/lint-baseline.json. --update records lower counts and never raises one.
--fix runs local eslint --fix first, then re-checks and ratchets the baseline down if improved. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

BASELINE = Path(".toolkit/lint-baseline.json")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", nargs="?", default=".")
    parser.add_argument("--update", action="store_true")
    parser.add_argument("--fix", action="store_true")
    args = parser.parse_args()
    eslint = Path(args.folder).resolve() / "node_modules" / ".bin" / ("eslint.cmd" if os.name == "nt" else "eslint")
    if not eslint.is_file():
        print("Status: fail: ESLint is not installed in that folder.")
        return 1
    if args.fix:
        subprocess.run([str(eslint), ".", "--fix"], cwd=args.folder, capture_output=True, text=True, encoding="utf-8", errors="replace")
    done = subprocess.run([str(eslint), ".", "-f", "json"], cwd=args.folder, capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        report = json.loads(done.stdout)
    except json.JSONDecodeError:
        print(f"Status: fail: ESLint did not run. {done.stderr.strip()[-200:]}")
        return 1
    found = Counter(str(message["ruleId"]) for file in report for message in file["messages"])
    allowed = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.is_file() else None
    worse = [f"{rule}: {n} (allowed {allowed.get(rule, 0)})" for rule, n in sorted(found.items())
             if allowed is not None and n > allowed.get(rule, 0)]
    if worse:
        print("\n".join(worse))
        print("Status: fail: new lint problems")
        return 1
    if args.update or args.fix or allowed is None:
        BASELINE.parent.mkdir(exist_ok=True)
        BASELINE.write_text(json.dumps(dict(sorted(found.items())), indent=2) + "\n", encoding="utf-8")
    print(f"Status: pass: {sum(found.values())} known problems left")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
