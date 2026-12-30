"""What the dashboard shows about ICM and the toolkit. Read-only: nothing here approves, runs or changes anything."""
from __future__ import annotations

import json
import statistics
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

from . import caps, usage

ACTUATOR = "http://127.0.0.1:9931/health"
NAMES = {"llm.local": "qwen3.5:4b", "llm.claude": "Claude", "llm.codex": "Codex", "llm.antigravity": "Antigravity",
         "llm.vision": caps.VISION}


def scoreboard(jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Per model, only what was measured. A draft counts once for each model that had a try at it."""
    scores: Dict[str, Dict[str, Any]] = {}

    def count(model: str, ok: bool, seconds: float | None) -> Dict[str, Any]:
        row = scores.setdefault(model, {"model": model, "run": 0, "done": 0, "failed": 0,
                                        "passed_first": 0, "passed_later": 0, "median_seconds": []})
        row["run"] += 1
        row["done" if ok else "failed"] += 1
        if seconds is not None:
            row["median_seconds"].append(seconds)
        return row

    for job in jobs:
        if job["state"] not in ("done", "failed"):
            continue
        if job["cap"] == "llm.draft":
            tries = job["usage"].get("attempts", [])
            for model in dict.fromkeys(t["model"] for t in tries):
                mine = [t for t in tries if t["model"] == model]
                passed = any(t["passed"] for t in mine)
                row = count(model, passed, sum(t["seconds"] for t in mine))
                if passed:
                    row["passed_first" if tries[0]["passed"] else "passed_later"] += 1
            continue
        model = NAMES.get(job["cap"])
        if job["cap"] == "llm.coder":  # a job that crashed reported no model, but its request says which
            model = job["usage"].get("model") or (
                caps.BIG_CODER if caps.BIG_RE.match(job["args"]["prompt"]) else caps.CODER)
        timed = job["started"] and job["finished"]
        count(model or job["cap"], job["state"] == "done", job["finished"] - job["started"] if timed else None)
    for row in scores.values():
        times = row["median_seconds"]
        row["median_seconds"] = round(statistics.median(times), 1) if times else None
    return sorted(scores.values(), key=lambda r: -r["run"])


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _online(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=1) as response:
            return response.status == 200
    except OSError:
        return False


def _tail(path: Path, count: int) -> List[dict]:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[-count:]
    except OSError:
        return []
    rows = []
    for line in reversed(lines):
        try:
            rows.append(json.loads(line))
        except ValueError:
            pass
    return rows


def read(root: Path, actuator_url: str = ACTUATOR) -> Dict[str, Any]:
    toolkit = root / ".toolkit"
    cartridges = [c for c in map(_json, sorted((root / "icm-actuator" / "cartridges").glob("*.json"))) if c]
    shelf = []
    for waiting, base in ((False, toolkit / "library"), (True, toolkit / "library" / "_pending")):
        for path in sorted(base.glob("*/entry.json")):
            entry = _json(path)
            if entry:
                shelf.append({"name": str(entry.get("name", path.parent.name)), "summary": str(entry.get("summary", "")),
                              "kind": str(entry.get("kind", "tool")), "waiting": waiting,
                              **{field: str(entry.get(field, "")) for field in ("source", "why", "licence", "proposed_by")}})
    return {
        "icm": {"online": _online(actuator_url),
                "cartridges": [{k: str(c.get(k, "")) for k in ("name", "summary", "risk")} for c in cartridges]},
        "toolkit": {"shelf": shelf, "activity": _tail(toolkit / "activity.jsonl", 14),
                    "research_on": (_json(toolkit / "lookup.json") or {}).get("research") is True,
                    "searches": len(_tail(toolkit / "research-log.jsonl", 10000))},
        "usage": usage.recent(),
        "week": usage.week(),
        "lessons": usage.learned(),
    }
