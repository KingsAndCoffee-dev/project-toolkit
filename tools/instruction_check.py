#!/usr/bin/env python3
"""Guard the files AI agents obey: unreviewed edits, hidden characters, unsafe directives.

    python3 path/to/instruction_check.py [--update-baseline]     (run from your project root)

Run --update-baseline only after a person has reviewed the changes. Reads tracked instruction files only. Stdlib only.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

BASELINE = Path(".toolkit/instruction-hashes.json")
WATCHED = ("AGENTS.md", "*/AGENTS.md", "CLAUDE.md", "*/CLAUDE.md", "GEMINI.md", ".claude/*.md")
HIDDEN = {*range(0x200B, 0x2010), *range(0x202A, 0x202F), *range(0x2066, 0x206A)}
# Built from fragments so this file never trips its own scan.
UNSAFE = [
    (re.compile("dangerously" + r"-skip-permissions", re.IGNORECASE), "turns permission checks off"),
    (re.compile("ignore (all |any )?(previous|prior|above) " + "instructions", re.IGNORECASE), "prompt-injection phrase"),
    (re.compile(r"(curl|wget)\s[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh\b", re.IGNORECASE), "download piped to a shell"),
]


def main() -> int:
    tracked = subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.split("\0")
    files = sorted(name for name in tracked if name and any(fnmatch.fnmatch(name, pattern) for pattern in WATCHED))
    hashes = {name: hashlib.sha256(Path(name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for name in files if Path(name).is_file()}
    if "--update-baseline" in sys.argv:
        BASELINE.parent.mkdir(exist_ok=True)
        BASELINE.write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")
        print(f"Recorded {len(hashes)} reviewed files.")
        return 0
    problems = []
    if not BASELINE.is_file():
        if hashes:  # nothing to guard yet is fine; instruction files with no review are not
            problems.append("no reviewed baseline yet: review the files, then run --update-baseline")
    else:
        known = json.loads(BASELINE.read_text(encoding="utf-8"))
        problems += [f"{name}: changed since the last review" for name in sorted({*known, *hashes}) if known.get(name) != hashes.get(name)]
    for name in hashes:
        for number, line in enumerate(Path(name).read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if any(ord(char) in HIDDEN for char in line):
                problems.append(f"{name}:{number}: hidden characters")
            problems += [f"{name}:{number}: {label}" for rule, label in UNSAFE if rule.search(line)]
    for line in problems:
        print(line)
    print(f"Status: {'pass' if not problems else f'fail: {len(problems)}'}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
