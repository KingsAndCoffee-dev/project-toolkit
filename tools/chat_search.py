#!/usr/bin/env python3
"""Search old Claude Code chats on this computer for words, newest first.

    python3 chat_search.py "words to find" [how_many]
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path


def search(words: str, limit: int = 8, root: Path | None = None) -> list[str]:
    want = words.lower().split()
    found = []
    files = sorted((root or Path.home() / ".claude" / "projects").glob("*/*.jsonl"), key=lambda p: -p.stat().st_mtime)
    for path in files:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for raw in handle:
                if not all(w in raw.lower() for w in want):
                    continue
                try:
                    content = json.loads(raw)["message"]["content"]
                except (ValueError, KeyError, TypeError):
                    continue
                text = content if isinstance(content, str) else " ".join(b.get("text", "") for b in content if isinstance(b, dict))
                at = text.lower().find(want[0])
                if at < 0 or not all(w in text.lower() for w in want):
                    continue
                day = time.strftime("%m/%d", time.localtime(path.stat().st_mtime))
                found.append(f"{day} {path.parent.name[-30:]}/{path.stem[:8]}: {' '.join(text[max(0, at - 80):at + 160].split())}")
                break  # one hit per chat
        if len(found) >= limit:
            break
    return found


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.stdout.reconfigure(errors="replace")
    print("\n".join(search(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8)) or "Nothing found.")
