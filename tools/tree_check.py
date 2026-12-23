#!/usr/bin/env python3
"""Before a commit: conflict markers, whitespace damage, and stray or secret-looking new files.

    python3 path/to/tree_check.py     (run from your project root)

New files are judged by name only; their contents are not opened. Stdlib only.
"""

from __future__ import annotations

import re
import subprocess

STRAY = re.compile(r" \d+(\.(?!dll$|dylib$|so$|exe$|sys$|drv$|app$|bin$)[^/]*)?$|\.(orig|bak|rej|log)$", re.IGNORECASE)
OS_META = re.compile(r"(^|/)(?:\.DS_Store|desktop\.ini|Thumbs\.db|\.localized|Icon\r)$", re.IGNORECASE)
SECRET = re.compile(r"(^|/)\.env(?!\.example)|\.(key|pem|p12|pfx)$|(^|/)id_(rsa|ed25519|ecdsa|dsa)$")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def main() -> int:
    problems = [line for line in git("diff", "--check", "HEAD").splitlines() if not line.startswith("+")]
    new = git("ls-files", "--others", "--exclude-standard").splitlines()
    for name in new:
        if name.startswith(".toolkit/") or OS_META.search(name):
            continue
        if SECRET.search(name):
            problems.append(f"stray or secret-looking new file: {name}")
        elif STRAY.search(name):
            problems.append(f"stray new file (add to .gitignore; never delete OS/process files): {name}")
    for line in problems[:20]:
        print(line)
    print(f"Status: {'pass' if not problems else f'fail: {len(problems)}'}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
