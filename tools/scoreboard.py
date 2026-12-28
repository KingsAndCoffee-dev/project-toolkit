#!/usr/bin/env python3
"""SCOREBOARD: SQLite performance scoreboard for multi-AI routing (.toolkit/scoreboard.db).

CONTACTS: nothing. Reads and writes local .toolkit/scoreboard.db only.

    python3 tools/scoreboard.py record --task-type audit --ai codex --duration-ms 4200 --pass
    python3 tools/scoreboard.py best --task-type audit [--min-runs 2] [--json]
    python3 tools/scoreboard.py summary [--json]

Stdlib only. Tracks pass rate, latency, and retries so ai_router.py picks the cheapest reliable AI.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import sqlite3
import sys
import time
from pathlib import Path

DEFAULT_REL = Path(".toolkit") / "scoreboard.db"
COST_RANK = {"local": 0, "gemini": 1, "agy": 2, "grok": 3, "codex": 4, "claude": 5}


def _resolve_db(db_path: Path | str | None = None) -> Path:
    return Path(db_path) if db_path is not None else (Path.cwd() / DEFAULT_REL)


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts INTEGER NOT NULL,
            task_type TEXT NOT NULL,
            ai TEXT NOT NULL,
            duration_ms INTEGER NOT NULL,
            retries INTEGER NOT NULL DEFAULT 0,
            gate_pass INTEGER NOT NULL,
            tokens_est INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    return conn


@contextlib.contextmanager
def _connection(db_path: Path):
    """Open the scoreboard, commit or roll back like `with conn`, and always close it.

    sqlite3's own context manager leaves the connection open, which keeps the file
    locked on Windows and breaks cleanup of temporary folders.
    """
    conn = _connect(db_path)
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def record_run(
    task_type: str,
    ai: str,
    duration_ms: int,
    retries: int = 0,
    gate_pass: bool = True,
    tokens_est: int = 0,
    db_path: Path | str | None = None,
) -> int:
    """Insert one run record and return its row id."""
    p = _resolve_db(db_path)
    with _connection(p) as conn:
        cur = conn.execute(
            "INSERT INTO runs (ts, task_type, ai, duration_ms, retries, gate_pass, tokens_est) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (int(time.time()), task_type.strip().lower(), ai.strip().lower(), max(0, int(duration_ms)),
             max(0, int(retries)), 1 if gate_pass else 0, max(0, int(tokens_est))),
        )
        return int(cur.lastrowid)


def summarize(db_path: Path | str | None = None, task_type: str | None = None) -> list[dict]:
    """Return aggregated per-(task_type, ai) stats."""
    p = _resolve_db(db_path)
    if not p.is_file():
        return []
    where = "WHERE task_type = ?" if task_type else ""
    params = (task_type.strip().lower(),) if task_type else ()
    with _connection(p) as conn:
        rows = conn.execute(
            f"""
            SELECT task_type, ai, COUNT(*) AS runs,
                   AVG(gate_pass) AS pass_rate,
                   AVG(duration_ms) AS avg_ms,
                   AVG(retries) AS avg_retries
            FROM runs
            {where}
            GROUP BY task_type, ai
            """,
            params,
        ).fetchall()
    return [
        {
            "task_type": r[0],
            "ai": r[1],
            "runs": int(r[2]),
            "pass_rate": round(float(r[3]), 4),
            "avg_ms": round(float(r[4]), 1),
            "avg_retries": round(float(r[5]), 2),
        }
        for r in rows
    ]


def best_ai(task_type: str, db_path: Path | str | None = None, min_runs: int = 2) -> list[dict]:
    """Rank AIs for task_type: highest pass_rate, then cheapest cost tier, then lowest avg_ms."""
    rows = [r for r in summarize(db_path=db_path, task_type=task_type) if r["runs"] >= max(1, min_runs)]
    rows.sort(key=lambda r: (-r["pass_rate"], COST_RANK.get(r["ai"], 99), r["avg_ms"]))
    return rows


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, help="Path to scoreboard.db (default: .toolkit/scoreboard.db)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_rec = sub.add_parser("record", help="Record one AI run outcome")
    p_rec.add_argument("--task-type", required=True)
    p_rec.add_argument("--ai", required=True)
    p_rec.add_argument("--duration-ms", type=int, required=True)
    p_rec.add_argument("--retries", type=int, default=0)
    p_rec.add_argument("--tokens", type=int, default=0)
    grp = p_rec.add_mutually_exclusive_group(required=True)
    grp.add_argument("--pass", dest="passed", action="store_true")
    grp.add_argument("--fail", dest="passed", action="store_false")

    p_best = sub.add_parser("best", help="Rank AIs for a task type")
    p_best.add_argument("--task-type", required=True)
    p_best.add_argument("--min-runs", type=int, default=2)
    p_best.add_argument("--json", action="store_true")

    p_sum = sub.add_parser("summary", help="Show all scoreboard stats")
    p_sum.add_argument("--json", action="store_true")

    args = ap.parse_args(argv)
    if args.cmd == "record":
        record_run(args.task_type, args.ai, args.duration_ms, args.retries, args.passed, args.tokens, db_path=args.db)
        print(f"Status: pass: recorded {args.ai} run for '{args.task_type}'")
        return 0
    if args.cmd == "best":
        ranked = best_ai(args.task_type, db_path=args.db, min_runs=args.min_runs)
        if args.json:
            print(json.dumps(ranked, indent=2))
            return 0
        if not ranked:
            print("No AIs meet min-runs threshold.\nStatus: pass: 0 ranked")
            return 0
        for r in ranked:
            print(f"- {r['ai']}: {r['pass_rate']*100:.0f}% pass ({r['runs']} runs, {r['avg_ms']:.0f}ms avg)")
        print(f"Status: pass: {len(ranked)} ranked")
        return 0
    if args.cmd == "summary":
        rows = summarize(db_path=args.db)
        if args.json:
            print(json.dumps(rows, indent=2))
            return 0
        if not rows:
            print("No scoreboard runs recorded yet.\nStatus: pass: 0 row(s)")
            return 0
        for r in rows:
            print(f"- {r['task_type']} / {r['ai']}: {r['pass_rate']*100:.0f}% pass ({r['runs']} runs, {r['avg_ms']:.0f}ms avg)")
        print(f"Status: pass: {len(rows)} row(s)")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
