"""Show the first computer on the second one's screen, and lend it the first one's local models.

The first computer sends a read-only copy of its status over the SSH link it already uses. The second
computer only displays it: nothing in the copy becomes a job there, so nothing can be approved or run from it.

On the same call the second computer may hand back a waiting draft (RELAY kinds only: text in, text out). The
first computer runs it through its own queue and sends the answer on a later call. The second one holds a
lease on it meanwhile, so if the link drops the draft simply runs there instead. Nothing new listens anywhere.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

RELAY = ("llm.local", "llm.coder")  # drafting only: nothing that runs code, costs money or leaves the house
LEASE = 90
FRESH = 90  # seconds; an older copy means the other computer stopped sending
PATH = Path(os.environ.get("DSM_HOME") or Path.home() / ".dsm-orchestrator") / "peer.json"


def snapshot(name, node, busy, slots, jobs, activity) -> dict:
    rows = []
    for job in jobs[:20]:
        text = next((v for v in (job.get("args") or {}).values() if isinstance(v, str)), "")
        rows.append({"id": f"peer-{job['id']}", "cap": job["cap"], "state": job["state"],
                     "title": f"{name} #{job['id']} {job['cap']} {text}"[:120],
                     "at": job.get("started") or job.get("created"), "finished": job.get("finished")})
    rows += [{**entry, "id": f"peer-{entry['id']}", "title": f"{name} {entry['title']}"[:120]} for entry in activity[:10]]
    return {"name": name, "node": node, "busy": busy, "slots": slots, "activity": rows}


def receive(text: str, path: Path = PATH) -> None:
    try:
        data = json.loads(text)
        if not isinstance(data.get("name"), str):
            return
    except (ValueError, AttributeError):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    part.write_text(json.dumps(data), encoding="utf-8")
    os.replace(part, path)


def serve(store, data) -> dict:
    """On the second computer: file the answers that came in, keep leases alive, hand over waiting drafts."""
    for r in data.get("results", []):
        store.finish(r["id"], r["fence"], bool(r["ok"]), str(r["output"]), str(r["error"]))
    for held in data.get("renew", []):
        store.renew(held["id"], held["fence"], LEASE)
    jobs = []
    for _ in range(min(int(data.get("take", 0)), 1)):
        job = store.claim("peer", list(RELAY), LEASE)
        if job:
            jobs.append({"id": job["id"], "fence": job["fence"], "cap": job["cap"], "prompt": job["args"]["prompt"]})
    return {"jobs": jobs}


BORROWED = "for the other computer"  # marks a draft this computer runs for the other one


class Relay:
    """On the first computer: the drafts it is running for the second one."""

    def __init__(self):
        self.held = {}  # job id here -> the job over there

    def outgoing(self, store, free: bool) -> dict:
        results, renew = [], []
        for mine, theirs in self.held.items():
            job = store.get(mine)
            if job["state"] in ("done", "failed", "cancelled"):
                results.append({**theirs, "ok": job["state"] == "done", "output": job["output"] or "",
                                "error": job["error"] or ""})
            else:
                renew.append(theirs)
        return {"results": results, "renew": renew, "take": 1 if free and not self.held else 0}

    def accept(self, store, reply, sent: dict | None = None) -> None:
        """Call only after the other side answered, so a lost call sends the same answers again."""
        done = {r["id"] for r in (sent or {}).get("results", [])}
        self.held = {mine: theirs for mine, theirs in self.held.items() if theirs["id"] not in done}
        for job in reply.get("jobs", []):
            if not (isinstance(job, dict) and job.get("cap") in RELAY and isinstance(job.get("prompt"), str)
                    and 0 < len(job["prompt"]) <= 20000):
                continue
            mine = store.submit(job["cap"], {"prompt": job["prompt"]}, meta={"route": BORROWED})
            self.held[mine] = {"id": job["id"], "fence": job["fence"]}


def peer_free(path: Path = PATH) -> bool:
    """On the second computer: did the first one just say its GPU is idle?"""
    try:
        return (time.time() - path.stat().st_mtime < 15
                and not json.loads(path.read_text(encoding="utf-8"))["busy"].get("gpu"))
    except (OSError, ValueError, KeyError, AttributeError):
        return False


def merge(state: dict, path: Path = PATH) -> dict:
    try:
        if time.time() - path.stat().st_mtime > FRESH:  # this computer's clock, both times
            return state
        data = json.loads(path.read_text(encoding="utf-8"))
        name, node = data["name"], data["node"]
        rows = [{**row, "worker": "peer"} for row in data["activity"]]
        busy, slots = data["busy"], data["slots"]
    except (OSError, ValueError, KeyError, TypeError):
        return state
    return {**state, "computers": {**state["computers"], name: "peer"},
            "nodes": {**state["nodes"], **({name: node} if node else {})},
            "busy": {**state["busy"], "peer": busy}, "slots": {**state["slots"], "peer": slots},
            "activity": rows + state["activity"]}


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from dsm import caps
    from dsm.store import Store

    text = sys.stdin.buffer.read().decode("utf-8", "replace")
    receive(text)
    try:
        asked = json.loads(text)
        print(json.dumps(serve(Store(PATH.parent / "queue.db", caps.CAPS), asked)))
    except (ValueError, KeyError, TypeError):
        print(json.dumps({"jobs": []}))
