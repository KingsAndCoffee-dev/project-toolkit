#!/usr/bin/env python3
"""ENV CHECK: verify .env.example documents every env var referenced in code.

    python3 tools/env_check.py [--root .] [--example .env.example]

Stdlib only.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

SKIP = {".git", "node_modules", "__pycache__", ".venv", ".toolkit"}
PAT = re.compile(r"""(?:os\.environ\.get|os\.getenv)\(\s*['"]([A-Z][A-Z0-9_]+)['"]|process\.env\.([A-Z][A-Z0-9_]+)""")

def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--example", type=Path, default=Path(".env.example"))
    args = ap.parse_args(argv)
    ex = args.root / args.example
    documented = set()
    if ex.is_file():
        for line in ex.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s and not s.startswith("#") and "=" in s:
                documented.add(s.split("=", 1)[0].strip())
    used = set()
    for dp, dn, fn in os.walk(args.root):
        dn[:] = [d for d in dn if d not in SKIP]
        for f in fn:
            if not f.endswith((".py", ".js", ".ts", ".mjs", ".cjs")):
                continue
            text = (Path(dp) / f).read_text(encoding="utf-8", errors="ignore")
            for m in PAT.finditer(text):
                used.add(m.group(1) or m.group(2))
    missing = sorted(used - documented)
    for k in missing:
        print(f"FAIL  {k} used in code but missing from {args.example}")
    print(f"Status: {'fail' if missing else 'pass'}: {len(missing)} undocumented env var(s)")
    return 1 if missing else 0

if __name__ == "__main__":
    raise SystemExit(main())
