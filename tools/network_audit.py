#!/usr/bin/env python3
"""NETWORK AUDIT: keeps the promise "only these tools contact a server" true.

    python3 path/to/network_audit.py

Scans every tool for ways to reach the network (HTTP libraries, sockets, `git push/fetch/pull/clone`, and the CLIs
gh, claude, agy, curl, wget, yt-dlp, or a browser loading pages). Each tool that does must be listed in network_allow.json
with a one-line reason, and must say so on a `CONTACTS:` line in its header. Fails on an undeclared tool, a stale
declaration, or a missing CONTACTS line. Contacts nothing. Stdlib only.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ALLOW = TOOLS / "network_allow.json"
PATTERNS = {
    "http library": re.compile(r"\b(?:import|from)\s+(?:urllib\.request|urllib3|http\.client|requests|httpx|aiohttp|socket|ftplib|smtplib|http\.server)\b"
                               r"|require\(['\"](?:node:)?(?:https?|net|tls)['\"]\)|from ['\"](?:node:)?(?:https?|net|tls)['\"]|\bfetch\(|\.loadURL\(|\.goto\(|['\"]Page\.navigate['\"]"),
    "git remote": re.compile(r"""["']git["'][^\n)]*["'](?:push|fetch|pull|clone|ls-remote)["']"""),
    "network CLI": re.compile(r"""\[\s*["'](?:gh|claude|agy|curl|wget)["']|\bcmd\s*=\s*\[\s*["'](?:gh|claude|agy)["']|\bfrom called_it import gh\b|["']yt-dlp["']"""),
}
SUFFIXES = {".py", ".mjs", ".cjs", ".js"}


def uses_network(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    body = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(("#", "//", '"""')))
    if path.name == "network_audit.py":
        return []
    return sorted(label for label, pattern in PATTERNS.items() if pattern.search(body))


def main() -> int:
    sys.stdout.reconfigure(errors="replace")
    allowed = json.loads(ALLOW.read_text(encoding="utf-8")) if ALLOW.is_file() else {}
    problems = []
    seen = set()
    for path in sorted(TOOLS.iterdir()):
        if path.suffix not in SUFFIXES:
            continue
        found = uses_network(path)
        if found:
            seen.add(path.name)
            if path.name not in allowed:
                problems.append(f"{path.name}: reaches the network ({', '.join(found)}) but is not declared in network_allow.json")
            if "CONTACTS:" not in path.read_text(encoding="utf-8", errors="replace")[:3000]:
                problems.append(f"{path.name}: add a 'CONTACTS:' line to the header saying what it contacts")
    problems += [f"{name}: declared in network_allow.json but no longer reaches the network; remove it"
                 for name in sorted(set(allowed) - seen) if (TOOLS / name).exists()]  # a profile may not ship every tool
    for line in problems:
        print(line)
    print(f"Status: {'pass' if not problems else f'fail: {len(problems)}'}: {len(seen)} declared network tool(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        raise SystemExit(0)
    raise SystemExit(main())
