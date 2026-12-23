#!/usr/bin/env python3
"""LICENSE CHECK: verify a project has a LICENSE file and check package.json license.

    python3 tools/license_check.py [--root .] [--allow MIT Apache-2.0 BSD-3-Clause ISC]

Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--allow", nargs="*", default=["MIT", "Apache-2.0", "BSD-3-Clause", "ISC"])
    args = ap.parse_args(argv)
    issues = []
    if not any((args.root / n).is_file() for n in ("LICENSE", "LICENSE.md", "LICENSE.txt")):
        issues.append("missing LICENSE file at repo root")
    pkg = args.root / "package.json"
    if pkg.is_file():
        lic = json.loads(pkg.read_text(encoding="utf-8")).get("license", "")
        if lic and lic not in args.allow:
            issues.append(f"package.json license {lic!r} not in allowed list")
    for i in issues:
        print(f"FAIL  {i}")
    print(f"Status: {'fail' if issues else 'pass'}: {len(issues)} issue(s)")
    return 1 if issues else 0

if __name__ == "__main__":
    raise SystemExit(main())
