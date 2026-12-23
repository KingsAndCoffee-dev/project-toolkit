#!/usr/bin/env python3
"""REVIEW TRIGGER: a script, not the AI, decides when a second AI must check the work. Also measures whether it pays.

    python3 path/to/review_trigger.py check [--base origin/main] [--command "rm -rf build"]
    python3 path/to/review_trigger.py record --found yes|no [--note TEXT]
    python3 path/to/review_trigger.py stats

`check` prints REVIEW (exit 1) with the reasons, or SKIP (exit 0). REVIEW means: a deletion, a security or rules
change, a publish/push/send/purchase command, or a big diff. `record` logs what the reviewer found, and `stats`
shows the hit rate so you can drop the reviewer if it rarely finds anything real. Contacts nothing. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from fnmatch import fnmatchcase
from pathlib import Path

LOG = Path(".toolkit/review-log.jsonl")
SENSITIVE = ("agents.md", "*/agents.md", "claude.md", "*/claude.md", "gemini.md", "*/gemini.md", "gate.json", "round-table.md",
             "*/round-table.md", ".claude/*", ".github/*", ".env*", "*/.env*", "*auth*", "*secret*", "*password*", "*permission*",
             "*.pem", "*.key", "package-lock.json")
COMMAND = re.compile(
    r"\brm\s+-\w*[rf]|\bgit\s+(push|reset\s+--hard|clean|branch\s+-D)\b|\bnpm\s+publish\b|\bdrop\s+(table|database)\b|"
    r"\b(curl|wget)\b.*\s(-X\s*(POST|PUT|DELETE)|--data|-d\s)|\bsendmail\b|\bgh\s+(release|pr\s+merge|repo\s+delete)\b|\bdeploy\b|\bterraform\s+apply\b",
    re.IGNORECASE)
BIG_LINES = 400
MIN_RECORDS = 20
MIN_HIT_RATE = 0.10


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def reasons_for(base: str | None, command: str | None) -> list[str]:
    reasons = []
    if command and COMMAND.search(command):
        reasons.append(f"risky command: {command[:60]}")
    if base is not None:
        for entry in git("diff", "--numstat", "--no-renames", base).splitlines():
            added, removed, name = entry.split("\t", 2)
            if any(fnmatchcase(name.lower(), pattern) for pattern in SENSITIVE):
                reasons.append(f"security or rules file changed: {name}")
        reasons += [f"file deleted: {n}" for n in git("diff", "--name-only", "--diff-filter=D", base).splitlines()]
        total = sum(int(a) + int(r) for a, r, _ in (e.split("\t", 2) for e in git("diff", "--numstat", base).splitlines()) if a != "-")
        if total > BIG_LINES:
            reasons.append(f"big change: {total} lines (limit {BIG_LINES})")
    return reasons


def stats() -> str:
    rows = [json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines() if line.strip()] if LOG.is_file() else []
    found = sum(1 for r in rows if r.get("found"))
    if not rows:
        return "No reviews recorded yet."
    rate = found / len(rows)
    verdict = ""
    if len(rows) >= MIN_RECORDS and rate < MIN_HIT_RATE:
        verdict = f" Under {MIN_HIT_RATE:.0%} after {MIN_RECORDS}+ reviews: the second reviewer is probably not worth its cost."
    return f"{found} of {len(rows)} reviews found a real problem ({rate:.0%}).{verdict}"


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    check = sub.add_parser("check")
    check.add_argument("--base", help="compare the working tree to this ref (e.g. origin/main)")
    check.add_argument("--command", help="a shell command an agent is about to run")
    record = sub.add_parser("record")
    record.add_argument("--found", choices=["yes", "no"], required=True)
    record.add_argument("--note", default="")
    sub.add_parser("stats")
    args = parser.parse_args(argv)

    if args.cmd == "check":
        reasons = reasons_for(args.base, args.command)
        print("REVIEW" if reasons else "SKIP")
        for reason in reasons[:20]:
            print("- " + "".join(c for c in reason if c.isprintable()))
        return 1 if reasons else 0
    if args.cmd == "record":
        LOG.parent.mkdir(exist_ok=True)
        with LOG.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "found": args.found == "yes", "note": args.note[:200]}) + "\n")
        print("Status: pass: recorded")
        return 0
    print(stats())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
