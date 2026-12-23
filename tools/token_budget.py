#!/usr/bin/env python3
"""TOKEN BUDGET: estimate token cost of AI instruction and context files.

    python3 tools/token_budget.py [PATH ...] [--max 4000] [--skills DIR ...]

--skills DIR adds the per-turn "skill catalog" cost: every DIR/*/SKILL.md description is loaded each turn.
Each file also shows how many prose lines run past 15 words (the ICM line rule). Stdlib only.
Exits 1 if total estimated tokens exceed --max.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

DEFAULT_FILES = ("AGENTS.md", "CLAUDE.md", "GEMINI.md", "AI-RULES.md", "CONTEXT.md")
FAT_DESC = 80  # a skill description over this many tokens is worth trimming

def estimate_tokens(text: str) -> int:
    return max(1, (len(text) + 3) // 4) if text else 0

def skill_description(text: str) -> str:
    if not text.startswith("---"):
        return ""
    end = text.find("\n---", 3)
    m = re.search(r"^description:\s*(?:[>|]-?\s*\n)?((?:[ \t]+.+\n?)+|.+)$", text[3:end if end > 0 else None], re.MULTILINE)
    return " ".join(line.strip() for line in m.group(1).splitlines()) if m else ""

def long_lines(text: str) -> int:
    count, in_code = 0, False
    for raw in text.splitlines():
        s = raw.strip()
        if s.startswith("```"):
            in_code = not in_code
        elif not in_code and s and not s.startswith(("#", "|", "<!--", "---")) and "://" not in s:
            count += len(re.sub(r"^([-*+]|\d+\.)\s+", "", s).split()) > 15
    return count

def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", type=Path)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--max", type=int, default=8000, dest="limit")
    ap.add_argument("--skills", type=Path, action="append", default=[], help="skills folder (repeatable)")
    args = ap.parse_args(argv)
    targets = args.paths or [args.root / f for f in DEFAULT_FILES if (args.root / f).is_file()]
    total = 0
    for p in targets:
        if p.is_file():
            text = p.read_text(encoding="utf-8", errors="ignore")
            tok = estimate_tokens(text)
            total += tok
            n = long_lines(text)
            print(f"{tok:6d} tokens  {p}" + (f"  ({n} lines over 15 words)" if n else ""))
    for folder in args.skills:
        descs = {s.parent.name: skill_description(s.read_text(encoding="utf-8", errors="ignore"))
                 for s in sorted(folder.glob("*/SKILL.md"))}
        tax = sum(estimate_tokens(d) for d in descs.values())
        total += tax
        print(f"{tax:6d} tokens  skill catalog per turn: {folder} ({len(descs)} skills)")
        for name, d in descs.items():
            if estimate_tokens(d) > FAT_DESC:
                print(f"        trim: {name} description is {estimate_tokens(d)} tokens")
    over = total > args.limit
    print(f"Status: {'fail' if over else 'pass'}: {total} tokens (limit {args.limit})")
    return 1 if over else 0

if __name__ == "__main__":
    raise SystemExit(main())
