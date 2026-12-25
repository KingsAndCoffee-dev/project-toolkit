#!/usr/bin/env python3
"""Show the latest jobs in the DSM queue: state, which computer ran it, error.

    python3 queue_jobs.py [how_many | job_id_with_hash like '#62']
"""
import os
import sqlite3
import sys
from pathlib import Path


def rows(db: Path, ask: str = "8") -> list[str]:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    one = ask.startswith("#")
    query = "select id, state, cap, worker, error, output from jobs " + ("where id = ?" if one else "order by id desc limit ?")
    out = []
    for i, state, cap, worker, error, output in con.execute(query, (ask.lstrip("#"),)):
        out.append(f"#{i} {state} {cap} on {worker or '-'}" + (f" | {str(error)[:120]}" if error else ""))
        if one:
            out.append(str(output or "")[:2000])
    con.close()
    return out


if __name__ == "__main__":
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    db = Path(os.environ.get("DSM_HOME") or Path.home() / ".dsm-orchestrator") / "queue.db"
    print("\n".join(rows(db, sys.argv[1] if len(sys.argv) > 1 else "8")) or "No jobs.")
