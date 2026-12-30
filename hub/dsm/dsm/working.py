"""Home's "what is working" picture: which projects are busy, which AI (or plain code) is on each, and on what.

Read only, from what is already on this computer: queued jobs, actuator runs, Claude's own chat logs (they name
the folder, the model and each helper it called) and Orca's windows. Nothing here starts anything.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List

from . import orca

RECENT = 1800  # finished work stays on the picture for half an hour
QUIET = 60     # a helper whose log has not moved for this long is not working now
NONE = "Not tied to a project"
MODEL = re.compile(r"claude-(opus|sonnet|haiku|fable)")
JOB_WHO = {"llm.claude": ("claude", "Claude"), "llm.codex": ("codex", "Codex"), "llm.antigravity": ("antigravity", "Antigravity"),
           "llm.local": ("free", "Free AI"), "llm.coder": ("free", "Free AI (code)"), "llm.draft": ("free", "Free AI (code)"),
           "llm.vision": ("free", "Free AI (pictures)"), "orca.agent": ("claude", "Agent"),
           "team.edit": ("codex", "Codex")}


def model_name(raw: str) -> str:
    found = MODEL.search(raw or "")
    return "Claude " + found.group(1).title() if found else raw or "Claude"


def tail(path: Path, size: int = 200_000) -> List[dict]:
    """The last part of a chat log, one record per line; the first, probably cut, line is dropped."""
    try:
        with path.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            start = max(0, handle.tell() - size)
            handle.seek(start)
            lines = handle.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return []
    rows = []
    for line in lines[1 if start else 0:]:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _last(rows: List[dict]) -> tuple:
    """(folder, model) as the log last gave them."""
    cwd = model = ""
    for row in reversed(rows):
        cwd = cwd or str(row.get("cwd") or "")
        said = row.get("message")
        if not model and isinstance(said, dict) and str(said.get("model", "")).startswith("claude"):
            model = said["model"]
        if cwd and model:
            break
    return cwd, model


def project_of(folder: str) -> str:
    parts = [p for p in re.split(r"[\\/]+", folder or "") if p]
    if ".claude" in parts:  # a worktree sits inside the project it belongs to
        parts = parts[:parts.index(".claude")]
    return parts[-1] if parts else NONE


def _row(project: str, kind: str, who: str, job: str, state: str, at: float) -> Dict[str, Any]:
    return {"project": project, "kind": kind, "who": who, "job": " ".join(str(job).split())[:160], "state": state, "at": at}


def chats(activity: List[dict], user: Path, now: float) -> List[dict]:
    """Claude chats that reported in, each with the helpers it called."""
    out, seen = [], set()
    for entry in activity:
        session = str(entry.get("id", "")).rsplit("-", 1)[-1]
        if not str(entry.get("title", "")).startswith("Claude: ") or not re.fullmatch(r"[0-9a-f]{8}", session):
            continue
        running = entry.get("state") == "running"
        if session in seen or not (running or now - entry.get("ended", 0) < RECENT):
            continue
        seen.add(session)
        log = next(iter((user / ".claude" / "projects").glob(f"*/{session}*.jsonl")), None)
        cwd, model = _last(tail(log)) if log else ("", "")
        project = project_of(cwd)
        out.append(_row(project, "claude", model_name(model), "Main chat: " + entry["title"][8:],
                        "working" if running else "done", entry.get("ended") or now))
        if running:
            out[-1]["cant"] = "This chat runs in the Claude app. Stop it there."
        if not log:
            continue
        for helper in (log.with_suffix("") / "subagents").glob("agent-*.jsonl"):
            try:
                moved = helper.stat().st_mtime
            except OSError:
                continue
            if now - moved > RECENT:
                continue
            try:
                meta = json.loads(helper.with_suffix(".meta.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                meta = {}
            job = meta.get("description") or meta.get("agentType") or "A helper task"
            out.append(_row(project, "claude", model_name(_last(tail(helper, 60_000))[1]), "Helper: " + job,
                            "working" if running and now - moved < QUIET else "done", moved))
            if out[-1]["state"] == "working":
                out[-1]["cant"] = "A helper of a chat in the Claude app. Stop it there."
    return out


def jobs(queued: List[dict], activity: List[dict], now: float, cant=lambda job: "") -> List[dict]:
    states = {"running": "working", "needs-approval": "ask", "ready": "waiting", "waiting": "waiting",
              "paused": "waiting", "done": "done", "failed": "failed"}
    out = []
    for job in queued:
        state = states.get(job.get("state"))
        at = job.get("finished") or job.get("started") or job.get("created") or now
        if not state or (state in ("done", "failed") and now - at > RECENT):
            continue
        args = job.get("args") or {}
        kind, who = JOB_WHO.get(job["cap"], ("code", "Plain code (no AI)"))
        used = (job.get("usage") or {}).get("model")
        asked = args.get("prompt") or args.get("query") or args.get("question") or job["cap"]
        if job["cap"] == "team.edit":
            kind = "antigravity" if args.get("program") == "antigravity" else "codex"
            who, asked = f"{kind.title()} (edits files)", f"{args.get('job')} [files: {args.get('files')}]"
        if job["cap"] == "orca.agent":
            who = f"{str(args.get('agent', 'agent')).title()} agent"
        elif used:
            who = model_name(used) if kind == "claude" else f"{who}: {used}"
        folder = str(args.get("path") or "").replace("\\", "/").strip("/")
        project = folder.split("/")[0] if folder and folder != "." else NONE
        if job["cap"] == "llm.vision" or "." in project:  # a path to one file at the top names no project
            project = NONE
        row = _row(project, kind, who, asked, state, at)
        if state not in ("done", "failed"):
            why = cant(job)
            row.update({"cant": why} if why else {"stop": {"kind": "job", "id": job.get("id")}})
        out.append(row)
    for entry in activity:  # actuator runs and free chats: not queued jobs
        cap = entry.get("cap")
        running = entry.get("state") == "running"
        at = entry.get("ended") or entry.get("at") or now
        if cap not in ("actuator", "llm.local") or not (running or now - at < RECENT):
            continue
        kind, who = ("free", "Free AI") if cap == "llm.local" else ("code", "Plain code (no AI)")
        row = _row(NONE, kind, who, entry.get("title", ""),
                   "working" if running else "failed" if entry.get("state") == "failed" else "done", at)
        if running:
            row["cant"] = "Quick work started outside this page. It cannot be stopped from here."
        out.append(row)
    return out


def windows(now: float) -> List[dict]:
    """Agent windows. Orca is only asked when it is already running: looking must not start it."""
    try:
        if not orca.find_orca() or not orca.reachable():
            return []
        view = orca.view()
    except (ValueError, OSError):
        return []
    out = []
    for row in view["rows"]:
        for window in row["terminals"]:
            if not window["live"]:
                continue
            title = window["title"]
            out.append({**_row(row["project"] or NONE, "claude", "Agent window", title,
                               "working" if window["busy"] else "waiting", window.get("last") or now),
                        "stop": {"kind": "window", "handle": window.get("handle", "")}})
    return out


def leading(leads: List[dict]) -> List[dict]:
    """Each one-chat lead and the helpers it has reported."""
    out = []
    for chat in leads:
        idle = ("Every step is ticked" if chat["finished"] else "Paused. Use the menu to continue" if chat["go"]
                else "Planning: waiting for your Go")
        doing = (chat["doing"] or "Leading this project") if chat["running"] else idle
        row = _row(chat["name"], chat["program"], f"{chat['leadName']} (lead)", doing,
                   "working" if chat["running"] else "done" if chat["finished"] else "waiting", chat["at"])
        if chat["running"]:
            row["stop"] = {"kind": "lead", "name": chat["name"]}
        if chat["cant_see"]:
            row["note"] = chat["cant_see"]
        out.append(row)
        for helper in chat.get("team") or []:
            child = _row(chat["name"], helper["program"], f"{helper['program'].capitalize()} (helper)", helper["job"],
                         "working", chat["at"])
            child["stop"] = {"kind": "helper", "name": chat["name"], "id": helper["id"]}
            out.append(child)
        for helper in chat["helpers"] or []:
            out.append({**_row(chat["name"], chat["program"], "Helper", helper, "working", chat["at"]),
                        "cant": "It stops when you stop its lead."})
    return out


def view(queued: List[dict], activity: List[dict], user: Path, now: float | None = None, leads: List[dict] = (),
         cant=lambda job: "") -> Dict[str, Any]:
    now = now or time.time()
    rows = leading(leads) + chats(activity, user, now) + jobs(queued, activity, now, cant) + windows(now)
    order = {"working": 0, "ask": 1, "waiting": 2, "failed": 3, "done": 4}
    projects: Dict[str, list] = {}
    for row in sorted(rows, key=lambda r: (order[r["state"]], -r["at"])):
        projects.setdefault(row.pop("project"), []).append(row)
    ranked = sorted(projects.items(), key=lambda p: (p[0] == NONE, order[p[1][0]["state"]], -max(r["at"] for r in p[1])))
    return {"projects": [{"name": name, "rows": found[:25]} for name, found in ranked]}
