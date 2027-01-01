#!/usr/bin/env python3
"""LESSONS: persistent failure/fix memory and repeated-win detector (.toolkit/lessons.jsonl).

CONTACTS: nothing. Reads and writes local .toolkit/lessons.jsonl only.

    python3 tools/lessons.py add --task "build ios" --failure "missing cert" --fix "run fastlane match"
    python3 tools/lessons.py find "ios build cert" [--limit 3] [--json]
    python3 tools/lessons.py record-win --pattern "lint:local" --summary "ran ruff + gate"
    python3 tools/lessons.py candidates [--min-count 3] [--json]

Stdlib only. Keeps agents from paying twice for the same mistake and flags 3x workflows for Royal Roast scripts.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

DEFAULT_REL = Path(".toolkit") / "lessons.jsonl"
WORD_RE = re.compile(r"[a-z0-9_]{2,}")
STOPWORDS = frozenset({"the", "and", "for", "with", "that", "this", "from", "into", "are", "was", "not", "run"})


def _resolve_path(path: Path | str | None = None) -> Path:
    return Path(path) if path is not None else (Path.cwd() / DEFAULT_REL)


def _tokens(text: str) -> set[str]:
    return {w for w in WORD_RE.findall(text.lower()) if w not in STOPWORDS}


def _load_records(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                rows.append(obj)
        except ValueError:
            continue
    return rows


def add_lesson(
    task: str,
    failure: str,
    fix: str,
    tags: list[str] | None = None,
    kind: str = "failure",
    path: Path | str | None = None,
) -> dict:
    """Append a failure/fix or win lesson record to lessons.jsonl."""
    p = _resolve_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {
        "ts": int(time.time()),
        "kind": kind if kind in ("failure", "win") else "failure",
        "task": task.strip(),
        "failure": failure.strip(),
        "fix": fix.strip(),
        "tags": [t.strip().lower() for t in (tags or []) if t.strip()],
    }
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def record_win(pattern: str, summary: str = "", path: Path | str | None = None) -> dict:
    """Log a verified workflow win under a reusable pattern key."""
    p = _resolve_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {
        "ts": int(time.time()),
        "kind": "win",
        "pattern": pattern.strip().lower(),
        "task": summary.strip() or pattern.strip(),
        "failure": "",
        "fix": summary.strip(),
        "tags": [pattern.strip().lower()],
    }
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def find_lessons(query: str, path: Path | str | None = None, limit: int = 3) -> list[dict]:
    """Return top-N failure/fix lessons ranked by keyword & tag overlap."""
    p = _resolve_path(path)
    q_toks = _tokens(query)
    if not q_toks:
        return []
    scored: list[tuple[float, int, dict]] = []
    for idx, rec in enumerate(_load_records(p)):
        if rec.get("kind") == "win" and not rec.get("failure"):
            continue
        hay = " ".join([
            str(rec.get("task", "")),
            str(rec.get("failure", "")),
            str(rec.get("fix", "")),
            " ".join(rec.get("tags") or []),
        ])
        r_toks = _tokens(hay)
        overlap = len(q_toks & r_toks)
        if overlap == 0:
            continue
        tag_bonus = 0.5 * len(q_toks & {str(t).lower() for t in (rec.get("tags") or [])})
        score = overlap + tag_bonus
        scored.append((score, idx, rec))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in scored[: max(1, limit)]]


def script_candidates(path: Path | str | None = None, min_count: int = 3) -> list[dict]:
    """Return verified win patterns seen >= min_count times (candidates for 0-token local scripts)."""
    p = _resolve_path(path)
    counts: Counter[str] = Counter()
    latest: dict[str, str] = {}
    for rec in _load_records(p):
        if rec.get("kind") != "win":
            continue
        pat = str(rec.get("pattern") or "").strip().lower()
        if not pat:
            continue
        counts[pat] += 1
        if rec.get("task"):
            latest[pat] = str(rec["task"])
    out = [
        {"pattern": pat, "count": cnt, "latest_summary": latest.get(pat, "")}
        for pat, cnt in counts.most_common()
        if cnt >= max(1, min_count)
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--path", type=Path, help="Path to lessons.jsonl (default: .toolkit/lessons.jsonl)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_add = sub.add_parser("add", help="Record a failure/fix lesson")
    p_add.add_argument("--task", required=True)
    p_add.add_argument("--failure", required=True)
    p_add.add_argument("--fix", required=True)
    p_add.add_argument("--tags", default="")
    p_add.add_argument("--kind", choices=("failure", "win"), default="failure")

    p_find = sub.add_parser("find", help="Find top relevant lessons for a query")
    p_find.add_argument("query")
    p_find.add_argument("--limit", type=int, default=3)
    p_find.add_argument("--json", action="store_true")

    p_win = sub.add_parser("record-win", help="Log a verified repeated workflow pattern")
    p_win.add_argument("--pattern", required=True)
    p_win.add_argument("--summary", default="")

    p_cand = sub.add_parser("candidates", help="List patterns verified >= min-count times")
    p_cand.add_argument("--min-count", type=int, default=3)
    p_cand.add_argument("--json", action="store_true")

    args = ap.parse_args(argv)
    if args.cmd == "add":
        tags = [t.strip() for t in args.tags.split(",") if t.strip()]
        add_lesson(args.task, args.failure, args.fix, tags=tags, kind=args.kind, path=args.path)
        print("Status: pass: recorded lesson")
        return 0
    if args.cmd == "record-win":
        record_win(args.pattern, args.summary, path=args.path)
        print(f"Status: pass: recorded win for '{args.pattern}'")
        return 0
    if args.cmd == "find":
        hits = find_lessons(args.query, path=args.path, limit=args.limit)
        if args.json:
            print(json.dumps(hits, indent=2))
            return 0
        if not hits:
            print("No matching lessons.\nStatus: pass: 0 lesson(s)")
            return 0
        for h in hits:
            print(f"- [{h.get('kind', 'failure')}] {h.get('task', '')} | Failure: {h.get('failure', '')} | Fix: {h.get('fix', '')}")
        print(f"Status: pass: {len(hits)} lesson(s)")
        return 0
    if args.cmd == "candidates":
        cands = script_candidates(path=args.path, min_count=args.min_count)
        if args.json:
            print(json.dumps(cands, indent=2))
            return 0
        if not cands:
            print("No script candidates yet.\nStatus: pass: 0 candidate(s)")
            return 0
        for c in cands:
            print(f"- {c['pattern']} ({c['count']}x): {c['latest_summary']}")
        print(f"Status: pass: {len(cands)} candidate(s)")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
