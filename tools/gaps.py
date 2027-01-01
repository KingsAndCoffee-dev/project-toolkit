#!/usr/bin/env python3
"""GAPS: what you keep asking for that nothing stored can answer. The shopping list for the library.

CONTACTS: nothing. It reads and writes .toolkit/gaps.json and .toolkit/gaps-state.json only.

    python3 gaps.py list              the open wishes, most asked first
    python3 gaps.py dismiss KEY       a person says "not needed"
    python3 gaps.py clear             forget them all

The prompt hook records a wish when a task-sounding prompt matches no stored tool, skill, technique or saved answer. Only keywords are kept
(never the prompt itself), so the file holds no private detail. A wish disappears by itself once the library can answer it. Stdlib only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import answer_cache

MIN_TOKENS = 5        # shorter prompts are chat, not tasks
MAX_WORDS = 8
MAX_GAPS = 200
HINT_EVERY = 6 * 3600  # one nudge per session (or per six hours when the AI tool gives no session id)
TASK_VERBS = re.compile(r"\b(build|make|create|write|add|fix|convert|generate|parse|extract|analy[sz]e|scan|compare|install|deploy|migrate|refactor|"
                        r"test|check|download|resize|compress|validate|format|rename|merge|split|summari[sz]e|scrape|plot|draw|design|export|import|"
                        r"automate|schedule|monitor|clean|transform|encode|decode|render|translate|optimi[sz]e|set up|setup|integrate|connect|sync)\b", re.IGNORECASE)
NOISE_TAGS = re.compile(
    r"<\s*/?\s*(?:bash-input|bash-stdout|bash-stderr|system-reminder|task-notification|agent-message|command-message|command-name|local-command-stdout|local-command-caveat)\b",
    re.IGNORECASE,
)


def path_of(root: Path, name: str) -> Path:
    return root / ".toolkit" / name


def read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)


FILLER = {"these", "those", "them", "there", "here", "some", "just", "want", "need", "like", "into", "then", "than", "also", "have", "has", "will", "would", "could", "should", "make", "sure", "using", "use", "get"}


def words_of(prompt: str) -> list[str]:
    seen: list[str] = []
    for w in answer_cache.tokens(prompt):
        if len(w) > 2 and w not in seen and w not in FILLER:
            seen.append(w)
    return seen[:MAX_WORDS]


def task_like(prompt: str) -> bool:
    if NOISE_TAGS.search(prompt):
        return False
    return len(answer_cache.tokens(prompt)) >= MIN_TOKENS and bool(TASK_VERBS.search(prompt))


def key_of(words: list[str]) -> str:
    return hashlib.sha256(" ".join(sorted(words)).encode()).hexdigest()[:16]


def record(root: Path, prompt: str) -> int:
    """Count one more ask for this kind of task. Returns how many times it has been asked."""
    if NOISE_TAGS.search(prompt):
        return 0
    words = words_of(prompt)
    if len(words) < 3:
        return 0
    path = path_of(root, "gaps.json")
    data = read(path)
    key = key_of(words)
    row = data.get(key) or {"words": words, "count": 0, "first": time.strftime("%Y-%m-%d"), "dismissed": False}
    row.update(count=row["count"] + 1, last=time.strftime("%Y-%m-%d"))
    data[key] = row
    if len(data) > MAX_GAPS:
        for old in sorted(data, key=lambda k: data[k].get("last", ""))[: len(data) - MAX_GAPS]:
            del data[old]
    write(path, data)
    return row["count"]


def hint_due(root: Path, session: str | None, now: float | None = None) -> bool:
    """True at most once per session. Remembers that it said so."""
    now = time.time() if now is None else now
    path = path_of(root, "gaps-state.json")
    state = read(path)
    same = (session and state.get("session") == session) or (not session and not state.get("session"))
    if same and now - float(state.get("at", 0)) < HINT_EVERY:
        return False
    write(path, {"session": session or "", "at": now})
    return True


def answered_now(root: Path, words: list[str]) -> bool:
    """True when the library already has something for these words (so the wish can be crossed off)."""
    try:
        return bool(answer_cache.find_tools(root, " ".join(words), min_words=max(2, len(words) // 2)))
    except Exception:
        return False


def open_gaps(root: Path, limit: int = 10) -> list[dict]:
    rows = [{"key": k, **v} for k, v in read(path_of(root, "gaps.json")).items() if not v.get("dismissed")]
    rows = [r for r in rows if not answered_now(root, r["words"])]
    return sorted(rows, key=lambda r: (-r["count"], r.get("last", "")))[:limit]


def dismiss(root: Path, key: str) -> bool:
    path = path_of(root, "gaps.json")
    data = read(path)
    if not re.fullmatch(r"[0-9a-f]{16}", key) or key not in data:
        return False
    data[key]["dismissed"] = True
    write(path, data)
    return True


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path("."))
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    sub.add_parser("clear")
    sub.add_parser("dismiss").add_argument("key")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.cmd == "list":
        rows = open_gaps(root)
        for r in rows:
            print(f"{r['key']}  asked {r['count']}x  {', '.join(r['words'])}")
        print(f"Status: pass: {len(rows)} open wish(es)")
        return 0
    if args.cmd == "dismiss":
        ok = dismiss(root, args.key)
        print("Dismissed." if ok else "Status: fail: no such wish")
        return 0 if ok else 1
    write(path_of(root, "gaps.json"), {})
    print("Cleared.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
