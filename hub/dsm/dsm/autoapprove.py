"""The person's own switch on the dashboard: let research jobs run without a click, for a limited time.

Only the Codex and Antigravity jobs the research loop writes itself (deep.py) qualify: read-only, plan tokens.
Drafts, typed requests and everything else still wait for a click. Off unless the person turns it on.

The switch and the list of jobs the loop wrote live in this process only: a file or an edited queue cannot turn it on
or slip a job in. A restart turns it off."""
from __future__ import annotations

import time
from pathlib import Path

from .store import content_hash

HOURS, MAX_JOBS = 10, 60
CAPS = ("llm.codex", "llm.antigravity")


_ON: dict = {}  # home -> (until, jobs left)
_WRITTEN: set = set()  # content hashes of the jobs the research loop wrote itself


def vouch(content: str) -> None:
    _WRITTEN.add(content)


def status(home: Path) -> dict:
    until, left = _ON.get(str(home), (0.0, 0))
    return {"on": until > time.time() and left > 0, "until": until, "left": left, "hours": HOURS, "max": MAX_JOBS}


def turn(home: Path, on: bool) -> dict:
    _ON[str(home)] = (time.time() + HOURS * 3600, MAX_JOBS) if on else (0.0, 0)
    return status(home)


def tick(store, home: Path) -> None:
    now = status(home)
    if not now["on"]:
        return
    left = now["left"]
    for job in reversed(store.recent(200)):
        if left and job["state"] == "needs-approval" and job["cap"] in CAPS and job["meta"].get("auto") == "research" \
                and content_hash(job, job["args"]) in _WRITTEN:
            if store.approve(job["id"]):
                left -= 1
    if left != now["left"]:
        _ON[str(home)] = (now["until"], left)
