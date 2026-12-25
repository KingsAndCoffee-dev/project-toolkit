#!/usr/bin/env python3
"""CATALOGUE: every tool, asset source and technique an internet search has found, kept for this and any later project.

    python3 catalogue.py search "game font"      finds that match, best first, with source link and licence
    python3 catalogue.py list                    the newest finds
    python3 catalogue.py file URL                put one on the toolkit shelf's waiting list, for the owner to approve

Every entry is a LINK other people wrote about, marked UNREVIEWED until the owner approves it on the shelf. Nothing here
is ever downloaded, installed or run. One file for the whole PC, in the shared folder. Local only. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import library
import web_get

LIMIT = 2000  # oldest go first
FIELDS = ("source", "title", "url", "text", "facts", "licence")


def path() -> Path:
    return web_get.shared_dir() / "catalogue.json"


def read() -> dict:
    try:
        data = json.loads(path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def add(cands: list[dict], query: str, kind: str) -> int:
    """Keep finds, one entry per link. Returns how many are new."""
    new = 0
    with web_get.locked("catalogue"):
        rows = read()
        for c in cands:
            if c["url"] not in rows:
                new += 1
                rows[c["url"]] = {**{f: str(c.get(f, ""))[:300] for f in FIELDS}, "kind": kind, "queries": [], "found": time.strftime("%Y-%m-%d"), "status": "unreviewed"}
                rows[c["url"]]["licence"] = str(c.get("licence") or "not stated, check before use")
            if c.get("why"):
                rows[c["url"]]["why"] = c["why"]
            asked = rows[c["url"]]["queries"]
            if query not in asked:
                rows[c["url"]]["queries"] = (asked + [query])[-8:]
        for url in sorted(rows, key=lambda u: rows[u]["found"])[:max(0, len(rows) - LIMIT)]:
            del rows[url]
        tmp = path().with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, indent=1), encoding="utf-8")
        tmp.replace(path())
    return new


def rejected_path() -> Path:
    return web_get.shared_dir() / "rejected.json"


def reject(cands: list[dict], query: str) -> None:
    """What was thrown out and why, newest 200, so the person can check the filter."""
    if not cands:
        return
    with web_get.locked("catalogue"):
        try:
            rows = json.loads(rejected_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rows = []
        new = [{"title": str(c.get("title", ""))[:200], "url": c["url"], "query": query, "why": c.get("why", {}), "found": time.strftime("%Y-%m-%d")} for c in cands]
        links = {c["url"] for c in new}
        rows = [r for r in rows if r["url"] not in links] + new
        rejected_path().write_text(json.dumps(rows[-200:], indent=1), encoding="utf-8")


def approved_links(root: Path | None) -> set[str]:
    if root is None:
        return set()
    try:
        return {str(e.get("source", "")) for e, _, pending in library.all_entries(library.store_dir(root, None)) if not pending}
    except Exception:  # no shelf here
        return set()


def search(words: list[str], limit: int = 5, root: Path | None = None) -> list[dict]:
    """Finds with at least half the words (two if there are two), best first."""
    words = [w.lower() for w in words]
    need = min(len(words), max(2, (len(words) + 1) // 2))
    scored = []
    for row in read().values():
        text = f"{row['title']} {row['text']} {' '.join(row['queries'])}".lower()
        hits = sum(bool(re.search(r"\b" + re.escape(w), text)) for w in words)
        if words and hits >= need:
            scored.append((hits, row))
    good = approved_links(root) if scored else set()
    return [{**row, "status": "approved" if row["url"] in good else "unreviewed"} for _, row in sorted(scored, key=lambda s: -s[0])[:limit]]


def line(row: dict) -> str:
    return f"{row['title']} [{row['status'].upper()}, licence: {row['licence']}] {row['url']}"


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path("."))
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("search").add_argument("words", nargs="+")
    sub.add_parser("list")
    sub.add_parser("file").add_argument("url")
    args = parser.parse_args(argv)
    if args.cmd == "file":
        row = read().get(args.url)
        if not row:
            print("Status: fail: that link is not in the catalogue")
            return 1
        import researcher
        problem = researcher.file_reference(args.root.resolve(), row, (row["queries"] or ["find"])[-1].split())
        print(f"Status: {'pass: it waits for the owner on the shelf' if problem is None else 'fail: ' + problem}")
        return problem is not None
    rows = search(" ".join(args.words).split(), 10, args.root.resolve()) if args.cmd == "search" else list(read().values())[-20:]
    for row in rows:
        print("- " + line(row) + (f"\n    {row['text'][:140]}" if row["text"] else ""))
    print(f"Status: {'pass' if rows else 'miss'}: {len(rows)} shown of {len(read())} kept. Descriptions are other people's words.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
