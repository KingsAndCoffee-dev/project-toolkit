#!/usr/bin/env python3
"""ROUND TABLE: may this work be pushed straight to the main branch, or is it held for review?

    python3 path/to/round_table.py [base]     (run from your project; base defaults to origin/main)

Prints PUSH (exit 0) or HOLD with the reasons (exit 1). It pushes nothing. Rules are read from ROUND-TABLE.md
as it is on the base branch, so a change cannot loosen the rules that judge it. Stdlib only.
"""

from __future__ import annotations

import re
import subprocess
import sys
from fnmatch import fnmatchcase
from pathlib import Path

# Always held, whatever ROUND-TABLE.md says. Lower case; "*" also crosses folders.
ALWAYS = (
    "round-table.md", "*/round-table.md", "agents.md", "*/agents.md", "claude.md", "*/claude.md", "gemini.md",
    "*/gemini.md", ".claude/*", ".github/*", "toolkit/*", "gate.json", ".toolkit/*", ".env*", "*/.env*", "*.key",
    "*.pem", "*.p12", "*.pfx",
)
LIMITS = {"max-files": 10, "max-lines": 300}
RULE = re.compile(r"^- (hold|max-files|max-lines):\s*`?([^`\s]+)`?", re.MULTILINE)


def git(top: str, *args: str) -> str:
    done = subprocess.run(["git", "-C", top, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        raise SystemExit(f"HOLD\n- git could not check this: {done.stderr.strip()[-200:]}")
    return done.stdout


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
    sys.stdout.reconfigure(errors="replace")
    top = git(".", "rev-parse", "--show-toplevel").strip()
    start = git(top, "merge-base", "HEAD", base).strip()
    holds, limits = list(ALWAYS), dict(LIMITS)
    if git(top, "ls-tree", "--name-only", base, "ROUND-TABLE.md").strip():
        for key, value in RULE.findall(git(top, "show", f"{base}:ROUND-TABLE.md")):
            if key == "hold":
                holds.append(value.lower())
            elif value.isdigit():
                limits[key] = int(value)

    changes: dict[str, int] = {}
    reasons = []
    for entry in git(top, "diff", "--numstat", "--no-renames", "-z", start).split("\0"):
        if entry:
            added, removed, name = entry.split("\t", 2)
            if added == "-":
                reasons.append(f"binary file: {name}")
            changes[name] = 0 if added == "-" else int(added) + int(removed)
    for name in git(top, "ls-files", "--others", "--exclude-standard", "-z").split("\0"):
        path = Path(top) / name
        if name and not name.startswith(".toolkit/") and path.is_file():
            data = path.read_bytes()
            if b"\0" in data:
                reasons.append(f"binary file: {name}")
            changes[name] = len(data.splitlines())

    reasons += [f"protected file: {name}" for name in changes if any(fnmatchcase(name.lower(), p) for p in holds)]
    reasons += [f"file deleted: {name}" for name in git(top, "diff", "--name-only", "--no-renames", "--diff-filter=D", "-z", start).split("\0") if name]
    for key, found in (("max-files", len(changes)), ("max-lines", sum(changes.values()))):
        if found > limits[key]:
            reasons.append(f"too big: {found} {key[4:]} (limit {limits[key]})")
    if reasons:
        print("HOLD")
        for reason in reasons[:20]:
            print("- " + "".join(char for char in reason if char.isprintable()))
        return 1
    print(f"PUSH: {len(changes)} files, {sum(changes.values())} lines")
    return 0


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        raise SystemExit(0)
    raise SystemExit(main())
