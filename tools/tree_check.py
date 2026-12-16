#!/usr/bin/env python3
"""Before a commit: conflict markers, whitespace damage, and stray or secret-looking new files.

    python3 path/to/tree_check.py [--fix]     (run from your project root)

--fix removes safe stray files (.DS_Store, .orig, .bak, .rej, .log) and trims trailing whitespace.
Secret-looking files and conflict markers are never auto-modified. Stdlib only.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

STRAY = re.compile(r" \d+(\.[^/]*)?$|\.(orig|bak|rej|log)$|(^|/)\.DS_Store$")
SECRET = re.compile(r"(^|/)\.env(?!\.example)|\.(key|pem|p12|pfx)$|(^|/)id_(rsa|ed25519|ecdsa|dsa)$")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def apply_safe_fixes() -> None:
    new = git("ls-files", "--others", "--exclude-standard").splitlines()
    for name in new:
        if not name.startswith(".toolkit/") and STRAY.search(name) and not SECRET.search(name):
            p = Path(name)
            if p.is_file():
                p.unlink()
                print(f"removed stray file: {name}")
    diff_lines = git("diff", "--check", "HEAD").splitlines()
    conflict_files = {line.split(":", 1)[0] for line in diff_lines if "conflict marker" in line}
    ws_files = {line.split(":", 1)[0] for line in diff_lines if "trailing whitespace" in line} - conflict_files
    for name in sorted(ws_files):
        p = Path(name)
        if p.is_file():
            raw = p.read_text(encoding="utf-8", errors="replace")
            cleaned = re.sub(r"[ \t]+(?=\r?\n|$)", "", raw)
            if cleaned != raw:
                p.write_text(cleaned, encoding="utf-8")
                print(f"trimmed trailing whitespace: {name}")


def main() -> int:
    if "--fix" in sys.argv:
        apply_safe_fixes()
    problems = [line for line in git("diff", "--check", "HEAD").splitlines() if not line.startswith("+")]
    new = git("ls-files", "--others", "--exclude-standard").splitlines()
    problems += [f"stray or secret-looking new file: {name}" for name in new
                 if not name.startswith(".toolkit/") and (STRAY.search(name) or SECRET.search(name))]
    for line in problems[:20]:
        print(line)
    print(f"Status: {'pass' if not problems else f'fail: {len(problems)}'}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
