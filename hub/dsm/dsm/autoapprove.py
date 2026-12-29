"""The person's own switch on the dashboard: let research jobs run without a click, for a limited time.

Only the Codex and Antigravity jobs the research loop writes itself (deep.py) qualify: read-only, plan tokens.
Drafts, typed requests and everything else still wait for a click. Off unless the person turns it on."""
from __future__ import annotations

import json
import time
from pathlib import Path

HOURS, MAX_JOBS = 10, 60
CAPS = ("llm.codex", "llm.antigravity")


def status(home: Path) -> dict:
    try:
        data = json.loads((home / "auto-research.json").read_text(encoding="utf-8"))
        until, left = float(data["until"]), int(data["left"])
    except (OSError, ValueError, KeyError, TypeError):
        until, left = 0.0, 0
    return {"on": until > time.time() and left > 0, "until": until, "left": left, "hours": HOURS, "max": MAX_JOBS}


def _save(home: Path, until: float, left: int) -> None:
    (home / "auto-research.json").write_text(json.dumps({"until": until, "left": left}), encoding="utf-8")


def turn(home: Path, on: bool) -> dict:
    _save(home, time.time() + HOURS * 3600 if on else 0.0, MAX_JOBS if on else 0)
    return status(home)


def tick(store, home: Path) -> None:
    now = status(home)
    if not now["on"]:
        return
    left = now["left"]
    for job in reversed(store.recent(200)):
        if left and job["state"] == "needs-approval" and job["cap"] in CAPS and job["meta"].get("auto") == "research":
            if store.approve(job["id"]):
                left -= 1
    if left != now["left"]:
        _save(home, now["until"], left)
