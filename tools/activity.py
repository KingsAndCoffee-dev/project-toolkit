#!/usr/bin/env python3
"""ACTIVITY AND PROGRESS: what the AI and the toolkit are doing, shown live in the window.

CONTACTS: nothing. Reads and writes .toolkit/activity.jsonl and .toolkit/progress.json only.

The toolkit and its hooks write short plain-language lines ("offered 2 approved items", "AI proposed pdf-tables, waiting for you"). An AI working through a
big job writes its plan and moves each phase along. The window shows both. It is a display only: nothing here approves, runs or unlocks anything, and the window
shows every word as plain text. Never put prompts, file contents or secrets in it; keywords and names only.

  activity.py plan "Title" "Phase one" "Phase two" ...   start (or restart) the progress list
  activity.py phase 3 doing|done|blocked|todo [--note "..."]
  activity.py stages DIR                                 read a build-plan folder (01-name/STAGE.md with output/check.md) into the progress list
  activity.py log "what just happened"
  activity.py show
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

STATUSES = ("todo", "doing", "done", "blocked")
MAX_LINES = 300
MAX_PHASES = 30
INVISIBLE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f​-‏‪-‮⁠-⁤﻿]")
WHO = ("toolkit", "ai", "you")


def clean(text: object, limit: int = 160) -> str:
    return " ".join(INVISIBLE.sub(" ", str(text)).split())[:limit]


def log_path(root: Path) -> Path:
    return root / ".toolkit" / "activity.jsonl"


def progress_path(root: Path) -> Path:
    return root / ".toolkit" / "progress.json"


def log(root: Path, who: str, text: str) -> None:
    """One line. Never raises: a full disk must not break a prompt."""
    try:
        path = log_path(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "who": who if who in WHO else "toolkit", "text": clean(text)}
        with path.open("a", encoding="utf-8") as h:
            h.write(json.dumps(row) + "\n")
        if path.stat().st_size > MAX_LINES * 400:
            keep = path.read_text(encoding="utf-8", errors="replace").splitlines()[-MAX_LINES:]
            path.write_text("\n".join(keep) + "\n", encoding="utf-8")
    except OSError:
        pass


def recent(root: Path, n: int = 40) -> list[dict]:
    try:
        lines = log_path(root).read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
    except OSError:
        return []
    rows = []
    for line in reversed(lines):  # newest first
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append({"at": clean(row.get("at", ""), 19), "who": row.get("who") if row.get("who") in WHO else "toolkit", "text": clean(row.get("text", ""))})
    return rows


def per_day(root: Path, days: int = 7) -> list[dict]:
    """How many things happened on each of the last N days (oldest first), for the window's small chart. Counts only; reads the same log."""
    today = time.time()
    keys = [time.strftime("%Y-%m-%d", time.localtime(today - 86400 * i)) for i in range(days - 1, -1, -1)]
    counts = dict.fromkeys(keys, 0)
    try:
        lines = log_path(root).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        lines = []
    for line in lines:
        day = line[8:18] if line.startswith('{"at": "') else ""
        if day in counts:
            counts[day] += 1
    return [{"day": k, "count": v} for k, v in counts.items()]


def read_progress(root: Path) -> dict:
    try:
        data = json.loads(progress_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"title": "", "phases": []}
    phases = []
    for p in (data.get("phases") if isinstance(data, dict) else None) or []:
        if isinstance(p, dict):
            phases.append({"name": clean(p.get("name", ""), 90), "status": p.get("status") if p.get("status") in STATUSES else "todo", "note": clean(p.get("note", ""), 200)})
    return {"title": clean(data.get("title", ""), 90) if isinstance(data, dict) else "", "phases": phases[:MAX_PHASES]}


def write_progress(root: Path, data: dict) -> None:
    path = progress_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def set_plan(root: Path, title: str, names: list[str]) -> str:
    names = [clean(n, 90) for n in names if clean(n, 90)][:MAX_PHASES]
    if not names:
        return "A plan needs at least one phase."
    write_progress(root, {"title": clean(title, 90), "phases": [{"name": n, "status": "todo", "note": ""} for n in names]})
    log(root, "ai", f"started the plan: {clean(title, 60)} ({len(names)} phases)")
    return f"Plan saved: {len(names)} phases."


def set_phase(root: Path, number: int, status: str, note: str = "") -> str:
    data = read_progress(root)
    if status not in STATUSES:
        return "Status must be one of: " + ", ".join(STATUSES)
    if not 1 <= number <= len(data["phases"]):
        return f"There is no phase {number}. Start a plan first."
    phase = data["phases"][number - 1]
    phase["status"], phase["note"] = status, clean(note, 200)
    write_progress(root, data)
    log(root, "ai", f"phase {number} ({phase['name'][:40]}): {status}" + (f". {clean(note, 80)}" if note else ""))
    return f"Phase {number} is now {status}."


def sync_stages(root: Path, folder: Path) -> str:
    """Read an ICM-style build plan: numbered folders, each with STAGE.md and output/check.md. A stage is done when its check says 'Status: pass';
    the first unfinished stage is the one being worked on. Reads only; the checks are written by whoever does the stage."""
    stages = sorted(p for p in folder.iterdir() if p.is_dir() and re.match(r"\d\d-", p.name)) if folder.is_dir() else []
    if not stages:
        return "No numbered stage folders (like 01-audit/) found there."
    names, statuses = [], []
    for s in stages:
        head = ""
        try:
            head = next((ln.lstrip("# ").strip() for ln in (s / "STAGE.md").read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()), "")
        except OSError:
            pass
        names.append(head or s.name)
        try:
            check = (s / "output" / "check.md").read_text(encoding="utf-8", errors="replace")
        except OSError:
            check = ""
        statuses.append("done" if re.search(r"^Status:\s*pass", check, re.MULTILINE | re.IGNORECASE) else "blocked" if re.search(r"^Status:\s*(fail|blocked)", check, re.MULTILINE | re.IGNORECASE) else "todo")
    first = next((i for i, st in enumerate(statuses) if st != "done"), None)
    if first is not None and statuses[first] == "todo":
        statuses[first] = "doing"
    data = {"title": clean(folder.parent.name or folder.name, 90), "phases": [{"name": clean(n, 90), "status": s, "note": ""} for n, s in zip(names, statuses)][:MAX_PHASES]}
    write_progress(root, data)
    log(root, "toolkit", f"read the build plan {clean(folder.name, 40)}: {statuses.count('done')} of {len(statuses)} stages passed")
    return f"Plan saved: {len(data['phases'])} phases."


FRIENDLY = {
    "propose": lambda f: f"an AI proposed {f.get('kind', 'an item')} '{f.get('name', '')}'; it waits for your OK",
    "show": lambda f: f"an AI read the approved {f.get('kind', 'item')} '{f.get('name', '')}'",
    "use": lambda f: f"an approved tool ran: {f.get('name', '')}",
    "approve": lambda f: f"you approved '{f.get('name', '')}'",
    "add": lambda f: f"a tool was added to the waiting area: {f.get('name', '')}",
    "hit": lambda f: f"found a stored item that fits: {f.get('name', '') or 'see the list'} (saved a lookup)",
    "miss": lambda f: "nothing stored fits this task",
    "seed": lambda f: f"starter item put in the waiting area: {f.get('name', '')}",
}


def from_library(root: Path, event: str, fields: dict) -> None:
    make = FRIENDLY.get(event)
    if make:
        log(root, "you" if event == "approve" else "toolkit", make(fields))


def text(root: Path) -> str:
    data = read_progress(root)
    out = [data["title"] or "No plan yet."]
    out += [f"{i}. [{p['status']}] {p['name']}" + (f" - {p['note']}" if p["note"] else "") for i, p in enumerate(data["phases"], 1)]
    out += ["", "Recent:"] + [f"{r['at']} {r['who']}: {r['text']}" for r in recent(root, 10)]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path("."))
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("title")
    p.add_argument("phases", nargs="+")
    p = sub.add_parser("phase")
    p.add_argument("number", type=int)
    p.add_argument("status")
    p.add_argument("--note", default="")
    p = sub.add_parser("log")
    p.add_argument("text")
    p = sub.add_parser("stages")
    p.add_argument("dir", type=Path)
    sub.add_parser("show")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.cmd == "plan":
        msg = set_plan(root, args.title, args.phases)
    elif args.cmd == "phase":
        msg = set_phase(root, args.number, args.status, args.note)
    elif args.cmd == "stages":
        msg = sync_stages(root, args.dir.resolve())
    elif args.cmd == "log":
        log(root, "ai", args.text)
        msg = "Logged."
    else:
        print(text(root))
        return 0
    print(msg)
    return 0 if msg.startswith(("Plan saved", "Phase", "Logged")) and "no phase" not in msg else 1


if __name__ == "__main__":
    raise SystemExit(main())
