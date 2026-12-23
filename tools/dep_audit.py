#!/usr/bin/env python3
"""DEP AUDIT: check package.json and requirements.txt for unpinned dependencies.

    python3 tools/dep_audit.py [--root .]

Stdlib only. Flags wildcard (*, latest) or unpinned entries.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

UNPINNED_JS = re.compile(r"^(\*|latest|>=|>)$", re.IGNORECASE)

def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    args = ap.parse_args(argv)
    issues = []
    pkg = args.root / "package.json"
    if pkg.is_file():
        data = json.loads(pkg.read_text(encoding="utf-8"))
        for sec in ("dependencies", "devDependencies"):
            for name, ver in (data.get(sec) or {}).items():
                if UNPINNED_JS.match(str(ver).strip()):
                    issues.append(f"package.json:{sec}:{name} has unpinned version {ver!r}")
    req = args.root / "requirements.txt"
    if req.is_file():
        for i, line in enumerate(req.read_text(encoding="utf-8").splitlines(), 1):
            s = line.strip()
            if s and not s.startswith("#") and not any(op in s for op in ("==", ">=", "<=", "~=")):
                issues.append(f"requirements.txt:{i} unpinned dependency {s!r}")
    for msg in issues:
        print(f"FAIL  {msg}")
    print(f"Status: {'fail' if issues else 'pass'}: {len(issues)} issue(s)")
    return 1 if issues else 0

if __name__ == "__main__":
    raise SystemExit(main())
