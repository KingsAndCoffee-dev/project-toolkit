#!/usr/bin/env python3
"""STATS: is the library actually saving anything? One honest page of numbers.

CONTACTS: nothing. It reads files under .toolkit/ only.

    python3 stats.py [--root PATH] [--json]

Counts are real (things that happened). Token savings are labelled estimates, because nothing here can measure what an AI would have spent:
a saved answer is counted at its own length divided by 4, and a stored tool or skill hit at a flat 300 tokens. Measured savings: "unmeasured".
Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gaps  # noqa: E402
import library  # noqa: E402

FLAT_TOOL_HIT = 300


def rows(path: Path) -> list[dict]:
    try:
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError):
        return []


def collect(root: Path) -> dict:
    lib = rows(root / ".toolkit" / "library-log.jsonl")
    ans = rows(root / ".toolkit" / "answers-log.jsonl")
    count = lambda rs, ev: sum(r.get("event") == ev for r in rs)  # noqa: E731
    answer_hits = [r for r in ans if r.get("event") == "hit"]
    tool_hits = [r for r in answer_hits if str(r.get("how", "")).endswith("tool")]
    entries = library.all_entries(library.store_dir(root, None))
    approved = [e for e, _, pending in entries if not pending]
    waiting = [e for e, _, pending in entries if pending]
    by_kind = {k: sum(library.kind_of(e) == k for e in approved) for k in library.KINDS}
    lookups = len(answer_hits) + sum(r.get("event") in ("miss", "stale") for r in ans)
    estimate = sum(r.get("tokens", 0) for r in answer_hits if r not in tool_hits) + FLAT_TOOL_HIT * (len(tool_hits) + count(lib, "show"))
    return {
        "lookups": lookups, "answered_offline": len(answer_hits), "tool_runs": count(lib, "use"), "skill_or_technique_reads": count(lib, "show"),
        "proposed": count(lib, "propose"), "approved_items": by_kind, "waiting_for_approval": len(waiting),
        "open_wishes": len(gaps.open_gaps(root, 200)), "tokens_saved_estimate": estimate, "tokens_saved_measured": "unmeasured",
        "as_of": time.strftime("%Y-%m-%d"),
    }


def text(s: dict) -> str:
    kinds = ", ".join(f"{n} {k}{'s' if n != 1 else ''}" for k, n in s["approved_items"].items())
    rate = f" ({s['answered_offline'] / s['lookups']:.0%})" if s["lookups"] else ""
    return "\n".join([
        f"Library: {kinds}. {s['waiting_for_approval']} waiting for your OK.",
        f"Lookups answered offline: {s['answered_offline']} of {s['lookups']}{rate}. Tools run {s['tool_runs']} times; skills and techniques read {s['skill_or_technique_reads']} times.",
        f"Proposed by an AI so far: {s['proposed']}. Open wishes (asked for, nothing stored): {s['open_wishes']}.",
        f"Tokens not spent again: about {s['tokens_saved_estimate']:,} (an estimate, see the note in stats.py). Measured: {s['tokens_saved_measured']}.",
    ])


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    s = collect(args.root.resolve())
    print(json.dumps(s, indent=1) if args.json else text(s))
    print("Status: pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
