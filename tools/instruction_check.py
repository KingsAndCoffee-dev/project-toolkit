#!/usr/bin/env python3
"""Guard the files AI agents obey: unreviewed edits, hidden characters, unsafe directives.

    python3 path/to/instruction_check.py [--update-baseline]     (run from your project root)

Run --update-baseline only after a person has reviewed the changes. Reads tracked instruction files only. Stdlib only.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import shutil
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


SKIP = {".git", ".team", "node_modules", "__pycache__", ".venv"}  # not walked in a folder without git


def _git_files(root: Path) -> list[str] | None:
    """What git tracks or would add, or None when git cannot say. git is run by its full path only: by bare name,
    Windows would first run a git.exe left in the folder this was started from."""
    git = shutil.which("git") or ""
    if not os.path.isabs(git):
        return None
    done = subprocess.run([git, "-C", str(root), "-c", "core.fsmonitor=false", "ls-files", "-z", "--cached", "--others",
                           "--exclude-standard"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return None if done.returncode else done.stdout.split("\0")


def watched_files(root: Path) -> list[str]:
    names = _git_files(root)
    if names is None:
        names = []
        for folder, inner, files in os.walk(root):
            inner[:] = [d for d in inner if d not in SKIP]
            names += [(Path(folder) / file).relative_to(root).as_posix() for file in files]
    return sorted({n for n in names if n and any(fnmatch.fnmatch(n, p) for p in WATCHED) and (root / n).is_file()})


def main() -> int:
    sys.stdout.reconfigure(errors="replace")
    root = Path(sys.argv[sys.argv.index("--root") + 1] if "--root" in sys.argv[:-1] else ".")
    if not root.is_dir():
        print("Status: fail: no such folder")
        return 1
    baseline = root / BASELINE
    hashes = {name: hashlib.sha256((root / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for name in watched_files(root)}
    if "--update-baseline" in sys.argv:
        baseline.parent.mkdir(exist_ok=True)
        baseline.write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")
        print(f"Recorded {len(hashes)} reviewed files.")
        return 0
    problems = []
    if not baseline.is_file():
        if hashes:  # nothing to guard yet is fine; instruction files with no review are not
            problems.append("no reviewed baseline yet: review the files, then run --update-baseline")
    else:
        known = json.loads(baseline.read_text(encoding="utf-8"))
        problems += [f"{name}: changed since the last review" for name in sorted({*known, *hashes}) if known.get(name) != hashes.get(name)]
    for name in hashes:
        for number, line in enumerate((root / name).read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if any(ord(char) in HIDDEN for char in line):
                problems.append(f"{name}:{number}: hidden characters")
            problems += [f"{name}:{number}: {label}" for rule, label in UNSAFE if rule.search(line)]
    for line in problems:
        print("".join(c if c.isprintable() else "?" for c in line))  # a file name may not add lines of its own
    if not hashes and not problems:  # not a pass: nothing was looked at
        print("Status: nothing checked: no instruction files found")
        return 0
    print(f"Status: {'pass' if not problems else f'fail: {len(problems)}'}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
