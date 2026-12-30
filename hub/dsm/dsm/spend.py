"""How much of each plan is used, what the leads cost, and what to suggest when a limit is close.

Only real readings are shown, each with when it was taken:
  Claude: the limit report in each lead turn (claude-usage.json).
  Codex: the limit fields its own session logs carry. Nothing else in those logs is kept.
  Antigravity: its "usage" command, which sends no prompt and costs nothing.
Suggestions are decided by code, as words and buttons. Nothing here moves or stops anything.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import caps, usage

WARN, NEAR_LIMIT = 0.80, 0.95
NAMES = {"claude": "Claude", "codex": "Codex", "antigravity": "Antigravity"}
CAPS = {"llm.claude": "claude", "llm.codex": "codex", "llm.antigravity": "antigravity"}
SHORT = {"5h": "last 5 hours", "week": "this week"}
DRAFTING = re.compile(r"\(free ai\)|\b(draft|write (?:the )?(?:words|wording|text|copy)|wording|summar|sample data|labels?|list of)", re.I)
AGY_KEEP = 180  # seconds
_LOCK = threading.RLock()
_AGY: Dict[str, tuple] = {}


def _when(at: float) -> str:
    then = time.localtime(at)
    today = time.strftime("%j %Y", then) == time.strftime("%j %Y")
    return time.strftime("%H:%M" if today else "%a %d %b %H:%M", then)


# --- readings: {program: [{"window", "used" (0..1), "resets", "at", "group"}]} -------------

def _claude_file(home: Path) -> Dict[str, list]:
    try:
        path = home / "claude-usage.json"
        saved = json.loads(path.read_text(encoding="utf-8"))
        written = path.stat().st_mtime
        return {str(k): [float(v[0]), float(v[1]), float(v[2]) if len(v) > 2 else written] for k, v in saved.items()}
    except (OSError, ValueError, TypeError, IndexError, KeyError, AttributeError):
        return {}


def remember(home: Path, windows: Dict[str, list]) -> None:
    """Keep Claude's latest reading: {window: [used, resets]}."""
    with _LOCK:
        merged = {**_claude_file(home), **{k: [v[0], v[1], time.time()] for k, v in windows.items()}}
        home.mkdir(parents=True, exist_ok=True)
        temp = home / "claude-usage.json.tmp"
        temp.write_text(json.dumps(merged), encoding="utf-8")
        os.replace(temp, home / "claude-usage.json")


def claude_used(home: Path, now: Optional[float] = None) -> tuple:
    """(highest share used, when that window resets), leaving out windows that have reset since they were read."""
    now = now or time.time()
    return max([(u, reset) for u, reset, _ in _claude_file(home).values() if reset > now], default=(0.0, 0.0))


def _claude(home: Path) -> List[dict]:
    names = {"five_hour": "5h", "seven_day": "week", "refused": "5h"}
    return [{"window": names[k], "used": u, "resets": reset, "at": at, "group": ""}
            for k, (u, reset, at) in _claude_file(home).items() if k in names]


def codex_dir() -> Path:
    return Path.home() / ".codex" / "sessions"


def _find_limits(value: Any, depth: int = 0) -> Optional[dict]:
    if depth < 5 and isinstance(value, dict):
        if isinstance(value.get("rate_limits"), dict):
            return value["rate_limits"]
        for inner in value.values():
            found = _find_limits(inner, depth + 1)
            if found:
                return found
    return None


def _codex(home: Path) -> List[dict]:
    """The newest limit reading in the newest session logs. Only the limit numbers and their time are read out."""
    try:
        newest = sorted(codex_dir().glob("*/*/*/*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)[:6]
    except OSError:
        return []
    for path in newest:
        try:
            with path.open("rb") as handle:
                handle.seek(max(0, path.stat().st_size - 200_000))
                lines = handle.read().decode("utf-8", "replace").splitlines()
        except OSError:
            continue
        for line in reversed(lines):
            if '"rate_limits"' not in line:
                continue
            try:
                event = json.loads(line)
                limits = _find_limits(event)
                at = datetime.fromisoformat(str(event.get("timestamp", "")).replace("Z", "+00:00")).timestamp() \
                    if event.get("timestamp") else path.stat().st_mtime
                rows = [{"window": "5h" if float(w["window_minutes"]) <= 600 else "week", "used": float(w["used_percent"]) / 100,
                         "resets": float(w["resets_at"]), "at": at, "group": ""}
                        for w in (limits.get("primary"), limits.get("secondary")) if w]
            except (ValueError, KeyError, TypeError, AttributeError, OSError):
                continue
            if rows:
                return rows
    return []


def _antigravity(home: Path) -> List[dict]:
    exe = caps.find_agy()
    if not exe:
        return []
    with _LOCK:
        kept = _AGY.get(exe)
        if kept and time.time() - kept[0] < AGY_KEEP:
            return kept[1]
        head = [sys.executable, exe] if exe.lower().endswith(".py") else [exe]
        try:
            done = subprocess.run([*head, "usage"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  timeout=20, stdin=subprocess.DEVNULL, env=caps.plan_env(),
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            text = done.stdout if done.returncode == 0 else ""
        except (OSError, subprocess.SubprocessError):
            text = ""
        rows = []
        for line in text.splitlines()[:40]:
            cells = [c.strip() for c in line.split("\t")]
            left = re.fullmatch(r"(\d{1,3}(?:\.\d+)?)%", cells[2]) if len(cells) >= 3 else None
            window = "week" if left and cells[1].lower().startswith("weekly") else "5h" if left and "five hour" in cells[1].lower() else ""
            if not window:
                continue
            try:
                resets = datetime.fromisoformat(cells[3].replace("Z", "+00:00")).timestamp() if len(cells) > 3 and cells[3] else 0.0
            except ValueError:
                resets = 0.0
            group = re.sub(r"[^A-Za-z ]", "", cells[0])[:40]
            rows.append({"window": window, "used": max(0.0, 1 - float(left.group(1)) / 100), "resets": resets,
                         "at": time.time(), "group": group})
        _AGY[exe] = (time.time(), rows)
        return rows


def readings(home: Path) -> Dict[str, List[dict]]:
    return {"claude": _claude(home), "codex": _codex(home), "antigravity": _antigravity(home)}


def _highest(rows: List[dict]) -> tuple:
    """(highest share used, when it resets) for the models a lead runs on; (None, 0) with no live reading."""
    now = time.time()
    live = [(r["used"], r["resets"]) for r in rows
            if (not r["resets"] or r["resets"] > now) and r["group"] in ("", "Gemini Models")]
    return max(live) if live else (None, 0.0)


def share(home: Path, program: str) -> tuple:
    return _highest({"claude": _claude, "codex": _codex, "antigravity": _antigravity}[program](home))


def rooms(have: Dict[str, List[dict]], found: List[str]) -> List[dict]:
    """For each program here: how much of its plan is left, in percent, or None with no reading."""
    out = []
    for program in found:
        used = _highest(have[program])[0]
        out.append({"id": program, "name": NAMES[program], "left": None if used is None else max(0, 100 - round(used * 100))})
    return out


def room_words(left: Optional[int]) -> str:
    return "no reading yet" if left is None else f"{left}% left"


# --- what each lead turn cost ------------------------------------------------

def record(home: Path, name: str, program: str, tokens: Optional[Dict[str, int]], model: str = "") -> None:
    entry = {"at": time.time(), "name": name, "program": program, "model": model, **(tokens or {})}
    with _LOCK:
        home.mkdir(parents=True, exist_ok=True)
        with (home / "lead-usage.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry) + "\n")


def turns(home: Path, limit: int = 2000) -> List[dict]:
    """Newest first. tokens is None when the program gave no number (stopped or failed)."""
    try:
        lines = (home / "lead-usage.jsonl").read_text(encoding="utf-8").splitlines()[-limit:]
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            e = json.loads(line)
            known = "read" in e
            out.append({"at": float(e["at"]), "name": str(e["name"]), "program": e["program"], "who": NAMES[e["program"]],
                        "tokens": int(e["read"]) + int(e["written"]) if known else None,
                        "cached": int(e.get("cached", 0)) if known else 0, "how": "measured" if known else "unknown",
                        "model": str(e.get("model") or "")})
        except (ValueError, KeyError, TypeError):
            continue
    return out[::-1]


def _job_tokens(job: dict) -> Optional[int]:
    used = (job.get("usage") or {}).get("tokens")
    if not isinstance(used, dict) or not used:
        return None
    keys = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    if job["cap"] != "llm.claude":  # the others count re-read tokens inside input_tokens
        keys = keys[:2]
    try:
        return sum(int(used.get(k) or 0) for k in keys)
    except (ValueError, TypeError):
        return None


def view(home: Path, store, have: Optional[Dict[str, List[dict]]] = None) -> Dict[str, Any]:
    """Plain rows for Home. Each says whether it was measured, is an estimate, or is unknown."""
    rows, now = [], time.time()
    have = have or readings(home)
    for program, name in NAMES.items():
        if not have[program]:
            rows.append({"label": f"{name}: plan left", "value": "No reading yet. It shows after the program has been used.",
                         "how": "unknown"})
            continue
        for r in sorted(have[program], key=lambda r: (r["group"] != "Gemini Models", r["group"], r["window"])):
            label = f"{name}: {SHORT[r['window']]}"
            label += f" ({r['group']})" if r["group"] and r["group"] != "Gemini Models" else ""
            if r["resets"] and r["resets"] <= now:
                rows.append({"label": label, "value": f"It has reset since the last reading ({_when(r['at'])}).", "how": "unknown"})
                continue
            rows.append({"label": label, "value": f"{round(r['used'] * 100)}% used", "how": "measured",
                         "note": f"As of {_when(r['at'])}." + (f" Resets {_when(r['resets'])}." if r["resets"] else "")})
    since = now - 7 * 86400
    all_turns = turns(home)
    jobs = [j for j in store.recent(500) if j["cap"] in CAPS and (j.get("finished") or 0) > since and j["state"] in ("done", "failed")]
    for program, name in NAMES.items():
        mine = [t["tokens"] for t in all_turns if t["program"] == program and t["at"] > since]
        mine += [_job_tokens(j) for j in jobs if CAPS[j["cap"]] == program]
        if not mine:
            continue
        known = [n for n in mine if n is not None]
        missing = len(mine) - len(known)
        value = (f"{sum(known):,} tokens in {len(known)} answer{'s' if len(known) != 1 else ''}" if known else "No number was given")
        value += f"; {missing} more gave no number" if missing and known else ""
        rows.append({"label": f"{name}: tokens, last 7 days", "value": value + ".", "how": "measured" if known else "unknown"})
    week = usage.week()
    if week["tasks"]:
        rows.append({"label": "Your other Claude chats, last 7 days", "how": "estimate",
                     "value": f"About {week['units']:,} units of work in {week['tasks']} tasks."})
    return {"rows": rows, "turns": all_turns[:12]}


# --- what to suggest ----------------------------------------------------------

def warnings(have: Dict[str, List[dict]]) -> List[str]:
    """One plain sentence for each program at 80% or more."""
    out = []
    for program, name in NAMES.items():
        used, resets = _highest(have[program])
        if used is None or used < WARN:
            continue
        text = f"{name} has used {round(used * 100)}% of its plan limit (as of {_when(max(r['at'] for r in have[program]))})."
        text += f" It resets at {_when(resets)}." if resets else ""
        if program == "claude":
            text += " At 95% a lead on Claude hands over to another AI by itself."
        out.append(text)
    return out


def suggest(have: Dict[str, List[dict]], chat: dict, tasks: List[dict], found: List[str], free_ai: bool = True) -> Optional[dict]:
    """For one project: what the person could do when its lead is close to a limit. None means fine as it is.

    chat: {"name", "lead", "running"}; tasks: the steps in its PLAN.md.
    """
    program = chat["lead"]
    used, resets = _highest(have[program])
    if used is None or used < WARN:
        return None
    kept = chat.get("keep") or {}
    if used < NEAR_LIMIT and kept.get("program") == program and (not kept.get("until") or time.time() < kept["until"]):
        return None  # the person said to carry on with this one
    name, tips = NAMES[program], []
    others = [r for r in rooms(have, found) if r["id"] != program and (r["left"] is None or r["left"] > round((1 - WARN) * 100))]
    others.sort(key=lambda r: -1 if r["left"] is None else r["left"], reverse=True)
    if others and chat["running"]:
        tips.append({"text": "It is working now. Press Stop first if you want to move its lead."})
    else:
        tips += [{"text": f"Move the lead to {r['name']} ({room_words(r['left'])}). Your Go stays; press Continue when ready.",
                  "button": f"Move to {r['name']}", "do": {"kind": "switch", "name": chat["name"], "to": r["id"]}} for r in others]
    drafting = [t["text"] for t in tasks if not t["done"] and DRAFTING.search(t["text"])]
    if free_ai and drafting:
        many = len(drafting) != 1
        tips.append({"text": f"Give {'these ' + str(len(drafting)) + ' drafting steps' if many else 'this drafting step'} to the "
                             "free AI on your computer: " + "; ".join(t.rstrip(" .") for t in drafting[:5]) + ".",
                     "button": "Open the free AI", "do": {"kind": "chat"}})
    elif free_ai:
        tips.append({"text": "Send drafts and summaries to the free AI on your computer.", "button": "Open the free AI",
                     "do": {"kind": "chat"}})
    if resets:
        tips.append({"text": f"Or wait until {name} resets at {_when(resets)}."})
    out = {"text": f"{chat['name']}: {name} is at {round(used * 100)}%.", "short": f"{name} {round(used * 100)}%", "tips": tips}
    if used < NEAR_LIMIT:
        out["keep"] = {"button": f"Keep using {name} until 95%", "do": {"kind": "keep", "name": chat["name"]}}
    return out
