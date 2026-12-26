#!/usr/bin/env python3
"""LOG SEARCH: find one line in work logs, reports and job results instead of rereading the files.

    python3 log_search.py "words" [--root DIR] [--limit 8] [--all] [--no-jobs]

Searches WORKLOG*.md and CHANGELOG*.md anywhere under --root, everything under reports/ and research_notes/
(--all: every Markdown and text file), and the DSM job queue's results. Every word must be on the line;
a word also matches longer words that start with it. Old chats: use chat_search.py.
SQLite FTS5, rebuilt in memory on each run, so nothing is written and nothing goes stale. Stdlib only.
"""

from __future__ import annotations

import argparse
import os
import re
import sqlite3
import sys
from pathlib import Path

from toolbox import SECRET

SKIP = {".git", ".stversions", "node_modules", "__pycache__", ".venv", "venv"}
NOTE_DIRS = {"reports", "research_notes"}
MAX_BYTES = 2_000_000
SHOWN = 220


def note_lines(root: Path, every: bool = False):
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP)
        inside = bool(NOTE_DIRS & set(Path(folder).relative_to(root).parts))
        for name in sorted(files):
            path = Path(folder) / name
            if path.suffix.lower() not in (".md", ".txt") or "sync-conflict" in name:
                continue
            if not (every or inside or name.upper().startswith(("WORKLOG", "CHANGELOG"))):
                continue
            try:
                if path.stat().st_size > MAX_BYTES:
                    continue
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for number, line in enumerate(text.splitlines(), 1):
                if line.strip():
                    yield f"{path.relative_to(root).as_posix()}:{number}", line.strip()


def queue_path() -> Path:
    return Path(os.environ.get("DSM_HOME") or Path.home() / ".dsm-orchestrator") / "queue.db"


def job_lines(db: Path):
    if not db.is_file():
        return
    try:
        con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
        try:
            rows = con.execute("select id, state, cap, output, error from jobs order by id desc").fetchall()
        finally:
            con.close()
    except sqlite3.Error as exc:
        print(f"Note: job results not searched ({exc})", file=sys.stderr)
        return
    for job, state, cap, output, error in rows:
        for line in f"{output or ''}\n{error or ''}".replace("\\n", "\n").splitlines():
            if line.strip():
                yield f"job #{job} {state} {cap}", line.strip()


def search(query: str, rows, limit: int = 8) -> list[str]:
    words = re.findall(r"\w+", query)
    if not words:
        return []
    con = sqlite3.connect(":memory:")
    try:
        con.execute("create virtual table notes using fts5(place unindexed, line)")
        con.executemany("insert into notes values (?, ?)", rows)
        match = " AND ".join(f'"{w}"*' for w in words)
        found = con.execute("select place, line from notes where notes match ? order by rank, rowid limit ?", (match, max(limit, 1))).fetchall()
    finally:
        con.close()
    out = []
    for place, line in found:
        line = SECRET.sub("[hidden]", line)
        at = max(line.lower().find(words[0].lower()) - 80, 0)
        out.append(f"{place}: {line[at:at + SHOWN]}")
    return out


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("words", nargs="+")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--all", action="store_true", help="every Markdown and text file, not only logs and reports")
    parser.add_argument("--no-jobs", action="store_true")
    args = parser.parse_args(argv)
    root = args.root.resolve()

    def rows():
        yield from note_lines(root, args.all)
        if not args.no_jobs:
            yield from job_lines(queue_path())

    try:
        found = search(" ".join(args.words), rows(), args.limit)
    except sqlite3.OperationalError as exc:
        print(f"Status: fail: this Python's SQLite cannot do full-text search ({exc})")
        return 1
    print("\n".join(found) or "No line has all of those words.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
