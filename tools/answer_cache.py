#!/usr/bin/env python3
"""ANSWER CACHE: keep every answer you paid for, so asking again costs nothing.

CONTACTS: nothing. It reads and writes files under .toolkit/answers/ only.

    python3 answer_cache.py lookup "how do I ..."     stored tools first (library), then saved answers; offline
    python3 answer_cache.py get "question"            a saved answer, with its age and whether a person checked it
    python3 answer_cache.py put "question" --answer "..." [--source URL] [--kind research] [--ttl 30]
    python3 answer_cache.py list | stats | prune [--days N] | forget ID | verify ID

gemini_cli.py ask/research use this automatically: a saved answer is served before any network call or key is needed,
and every fresh answer is saved. Saved answers are labeled "not verified" until a person checks them against their
sources, and are flagged stale after their time limit (research 30 days, ask 90). Questions or answers that look like
passwords, keys, emails or private data are never saved. Stdlib only.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rules_court import PRIVATE_RE, SECRET_RE

TTL_DAYS = {"research": 30, "ask": 90, "search": 14}  # search = results saved automatically from web searches; the web moves fast
SIMILAR = 0.8
DAY = 86400
TOKEN = re.compile(r"[a-z0-9][a-z0-9._+-]*")
STOP = {"the", "and", "for", "how", "what", "why", "can", "you", "does", "with", "that", "this", "are", "was", "about", "please", "tell", "give"}  # direction words (to, from, into, not, vs) are meaningful and kept


def store_dir(root: Path, override: str | None = None) -> Path:
    return Path(override or os.environ.get("TOOLKIT_ANSWERS") or root / ".toolkit" / "answers")


def tokens(text: str) -> list[str]:
    return [t.rstrip(".-_+") for t in TOKEN.findall(text.lower()) if t not in STOP and (len(t) > 1 or t.isdigit())]


def entry_id(kind: str, question: str) -> str:
    return hashlib.sha256((kind + "|" + " ".join(tokens(question))).encode()).hexdigest()[:16]  # ordered: word order changes meaning


# Same families gemini_cli.py refuses to send. Over-cautious on purpose: not saving a good answer costs one re-ask, saving a private one costs more.
PRIVATE_EXTRA = re.compile(r"\b(ssn|social security|medicare|ssdi|bank|routing|card number|password|passcode|invoice|customer list|salary|diagnosis|payroll|benefits?|customer|email|gmail|money|payment|billing|tax)\b", re.IGNORECASE)


def sensitive(*texts: str) -> bool:
    return any(SECRET_RE.search(t) or PRIVATE_RE.search(t) or PRIVATE_EXTRA.search(t) for t in texts)


def log(root: Path, event: str, **fields: object) -> None:
    path = root / ".toolkit" / "answers-log.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event, **fields}) + "\n")


def load_all(store: Path) -> list[dict]:
    rows = []
    for path in sorted(store.glob("*.json")) if store.is_dir() else []:
        try:
            rows.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return rows


def age_days(entry: dict, now: float | None = None) -> int:
    return int(((now or time.time()) - entry["saved_at"]) / DAY)


def is_stale(entry: dict, now: float | None = None) -> bool:
    return age_days(entry, now) > entry.get("ttl_days", TTL_DAYS.get(entry["kind"], 30))


def describe(entry: dict) -> str:
    days = age_days(entry)
    when = "today" if days == 0 else f"{days} day{'s' if days != 1 else ''} ago"
    check = "checked by a person" if entry.get("verified") else "NOT verified: a person has not checked it against its sources"
    return f"saved {when}; {check}" + ("; STALE, past its time limit" if is_stale(entry) else "")


def similar(a: str, b: str) -> bool:
    """Reworded questions match; a different number or version never does ("python 3.12" is not "python 3.9")."""
    sa, sb = tokens(a), tokens(b)
    critical = {"not", "never", "without", "no", "from", "to", "into", "before", "after"}
    if [w for w in sa if w in critical] != [w for w in sb if w in critical]:
        return False
    ta, tb = set(sa), set(sb)
    if difflib.SequenceMatcher(None, sa, sb).ratio() < SIMILAR:
        return False  # same words in a different order are a different question
    if len(ta) < 3 or len(tb) < 3 or {t for t in ta if any(c.isdigit() for c in t)} != {t for t in tb if any(c.isdigit() for c in t)}:
        return False
    return len(ta & tb) / len(ta | tb) >= SIMILAR


def find(store: Path, question: str, kind: str | None = None) -> tuple[dict | None, str]:
    rows = [r for r in load_all(store) if kind in (None, r["kind"])]
    for r in rows:
        if r["id"] == entry_id(r["kind"], question) and tokens(question) == tokens(r["question"]):
            return r, "exact"
    matches = [r for r in rows if similar(question, r["question"])]
    if matches:
        query = tokens(question)
        def rank(row):
            score = difflib.SequenceMatcher(None, query, tokens(row["question"])).ratio()
            return (not is_stale(row), score, row.get("verified", False), row["saved_at"])
        return max(matches, key=rank), "similar"
    return None, ""


def save(root: Path, store: Path, kind: str, question: str, answer: str, sources: list | None = None, model: str = "",
         ttl: int | None = None) -> str:
    """Returns "saved", or the reason it was not."""
    if not question.strip() or not answer.strip():
        return "empty"
    if sensitive(question, answer):
        log(root, "skipped-private", kind=kind)
        return "private"
    store.mkdir(parents=True, exist_ok=True)
    previous, _ = find(store, question, kind)
    entry = {"id": entry_id(kind, question), "kind": kind, "question": question.strip()[:500], "answer": answer.strip(),
             "sources": sources or [], "model": model, "saved_at": time.time(), "saved": datetime.now().strftime("%Y-%m-%d"),
             "ttl_days": ttl or TTL_DAYS.get(kind, 30), "hits": previous["hits"] if previous else 0, "verified": False,
             "tokens_est": max(1, len(answer) // 4)}
    (store / f"{entry['id']}.json").write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")
    log(root, "put", kind=kind, id=entry["id"])
    return "saved"


def get(root: Path, store: Path, question: str, kind: str | None = None, allow_stale: bool = False) -> tuple[dict | None, str]:
    """(entry, state) where state is fresh | stale | miss. Counts a hit only when the answer will be used."""
    entry, how = find(store, question, kind)
    if not entry:
        log(root, "miss", kind=kind or "any")
        return None, "miss"
    if is_stale(entry) and not allow_stale:
        log(root, "stale", id=entry["id"])
        return entry, "stale"
    entry["hits"] = entry.get("hits", 0) + 1
    (store / f"{entry['id']}.json").write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")
    log(root, "hit", id=entry["id"], how=how, tokens=entry["tokens_est"])
    return entry, "stale" if is_stale(entry) else "fresh"


def render(entry: dict) -> str:
    out = [entry["answer"]]
    if entry["sources"]:
        out.append("\nSources:")
        out += [f"{i}. {u if t == u else f'{t}  {u}'}" for i, (t, u) in enumerate(entry["sources"][:15], 1)]
    return "\n".join(out)


def stats_text(root: Path) -> str:
    path = root / ".toolkit" / "answers-log.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.is_file() else []
    hits = [r for r in rows if r["event"] == "hit"]
    asks = len(hits) + sum(r["event"] in ("miss", "stale") for r in rows)
    if not asks:
        return "No lookups recorded yet."
    saved = sum(r.get("tokens", 0) for r in hits)
    return (f"{len(hits)} of {asks} lookups were answered from saved answers ({len(hits) / asks:.0%}). "
            f"Roughly {saved:,} answer tokens were not paid for again (an estimate: characters divided by 4).")


def _one(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def find_tools(root: Path, question: str, min_words: int = 1) -> list[dict]:
    """Approved library tools whose name, summary or tags match at least `min_words` distinct words of the question."""
    import library
    words = {w for w in re.findall(r"[a-z0-9]+", question.lower()) if len(w) > 2 and w not in STOP}
    words = {_one(w) for w in words}
    found, off = [], library.switched_off(root)
    for entry, _, pending in library.all_entries(library.store_dir(root, None)):
        if pending or entry["name"] in off:
            continue
        hay = " ".join([entry["name"].replace("-", " "), entry["summary"], *entry["tags"]]).lower()
        hit = words & {_one(w) for w in re.findall(r"[a-z0-9]+", hay)}  # whole words: "off" is not "offline"
        if len(hit) >= min_words:
            found.append(((len(hit), entry["name"].lower() in question.lower().split()), entry))
    return [e for _, e in sorted(found, key=lambda t: t[0], reverse=True)]


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--store")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("lookup", "get"):
        p = sub.add_parser(name)
        p.add_argument("question", nargs="+")
        p.add_argument("--kind", choices=sorted(TTL_DAYS))
        p.add_argument("--allow-stale", action="store_true")
    put = sub.add_parser("put")
    put.add_argument("question")
    put.add_argument("--answer")
    put.add_argument("--kind", choices=sorted(TTL_DAYS), default="research")
    put.add_argument("--source", action="append", default=[])
    put.add_argument("--ttl", type=int)
    for name in ("forget", "verify"):
        sub.add_parser(name).add_argument("id")
    prune = sub.add_parser("prune")
    prune.add_argument("--days", type=int, help="also drop anything older than this many days")
    sub.add_parser("list")
    sub.add_parser("stats")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    store = store_dir(root, args.store)

    if args.cmd in ("get", "lookup"):
        question = " ".join(args.question)
        if args.cmd == "lookup":
            tools = find_tools(root, question)
            if tools:
                import library
                library.log(root, "hit", query=question[:80], name=tools[0]["name"])
                print("A stored tool may already do this (free, offline):")
                for e in tools[:3]:
                    print(f"  {e['name']}: {e['summary']}\n    python3 library.py use {e['name']} -- ...")
                print("Status: tool")
                return 0
        entry, state = get(root, store, question, args.kind, args.allow_stale)
        if state == "miss":
            print(f"Nothing saved for \"{question}\". Ask online, then it will be saved.\nStatus: miss")
            return 1
        if state == "stale":
            print(f"A saved answer exists but it is {age_days(entry)} days old (limit {entry['ttl_days']}). "
                  "Ask again with --fresh, or use --allow-stale if it will do.\nStatus: stale")
            return 3
        print(f"[saved answer: {describe(entry)}]\n")
        print(render(entry))
        print("Status: hit")
        return 0
    if args.cmd == "put":
        answer = args.answer if args.answer is not None else (sys.stdin.read() if not sys.stdin.isatty() else "")
        result = save(root, store, args.kind, args.question, answer, [[s, s] for s in args.source], ttl=args.ttl)
        print({"saved": "Saved.", "private": "Not saved: it looks like it contains a password, key or private data.",
               "empty": "Not saved: the question or answer is empty."}[result])
        return 0 if result == "saved" else 1
    rows = load_all(store)
    if args.cmd == "list":
        for r in sorted(rows, key=lambda r: -r["saved_at"]):
            print(f"{r['id']}  {r['kind']:<8} {describe(r)}\n    {r['question'][:90]}")
        print(f"Status: pass: {len(rows)} saved answer(s)")
        return 0
    if args.cmd == "stats":
        print(stats_text(root))
        return 0
    if args.cmd == "prune":
        gone = [r for r in rows if is_stale(r) or (args.days and age_days(r) > args.days)]
        for r in gone:
            (store / f"{r['id']}.json").unlink(missing_ok=True)
        print(f"Removed {len(gone)} old answer(s).")
        return 0
    target = store / f"{args.id}.json"
    if not target.is_file():
        print(f"Status: fail: no saved answer {args.id}")
        return 1
    if args.cmd == "forget":
        target.unlink()
        print("Forgotten.")
        return 0
    entry = json.loads(target.read_text(encoding="utf-8"))
    entry.update(verified=True, verified_on=datetime.now().strftime("%Y-%m-%d"))
    target.write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")
    print("Marked as checked by a person.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
