"""What each finished task cost, read from the chat's own log. Runs on this PC and uses no model tokens.

Claude Code runs `usage.py` as a Stop hook. Units are tokens weighted by API price (re-read 0.1, saved 2, written 5);
how a subscription's limit counts them is not published, so treat them as estimates.
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys
import time
from pathlib import Path

LOG = Path(os.environ.get("DSM_HOME") or Path.home() / ".dsm-orchestrator") / "usage.jsonl"
LONG_CHAT = 150_000
NOTES_LIMIT = 8_000  # characters, about 2k tokens: it is re-read on every step


# What recurs in recent tasks becomes advice for new chats, and drops away once it stops. The wording is fixed here:
# nothing from a chat or a web page can turn into an instruction, and nothing is blocked, installed or reconfigured.
LESSONS = (
    ("Long chat", "Finish a task, note it in WORKLOG.md, and suggest a new chat for the next one."),
    ("Big file reads", "Search for the lines you need, or have the local model summarize, before reading a whole file."),
    ("Heavy browser", "Read page text. Screenshot only to judge looks, at scale 0.5."),
    ("Long command output", "Filter command output (grep, tail) before it arrives."),
    ("could be one script", "When you would run a similar command several times, write one script."),
    ("commands failed", "Check paths, names and shell syntax before running a command."),
    ("Sonnet would", "For a small task on Opus, tell the person Sonnet would do."),
)


def _rows(path: Path):
    for line in path.read_text(encoding="utf-8", errors="ignore").split("\n"):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and isinstance(row.get("message"), dict) and not row.get("isSidechain"):
            yield row


def _head(command: str) -> str:
    """The program and first argument, ignoring a leading cd or export. Inline scripts differ each time, so skip them."""
    command = re.sub(r"""^(\s*(cd|export)\s+("[^"]*"|'[^']*'|[^\s;&]+)\s*(&&|;|\n))+""", "", command)
    return "" if "<<" in command else " ".join(command.split()[:2])


def _asked(row: dict) -> str:
    """The text of a message the person sent, or "" for tool results and notices the app adds."""
    if row.get("type") != "user" or row.get("isMeta") or row.get("isCompactSummary"):
        return ""
    content = row["message"].get("content")
    if isinstance(content, list):
        content = " ".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
    text = (content or "").strip() if isinstance(content, str) else ""
    return "" if text.startswith("<") else text


def last_task(path: Path) -> dict:
    task, seen, names = None, set(), {}
    for row in _rows(path):
        asked = _asked(row)
        if asked or task is None:
            task = {"asked": " ".join(asked.split())[:80], "units": 0, "reread": 0, "context": 0, "steps": 0,
                    "model": "", "failed": 0, "results": collections.Counter(), "repeats": collections.Counter()}
        message = row["message"]
        use = message.get("usage")
        if use and message.get("id") not in seen and message.get("model") != "<synthetic>":
            seen.add(message.get("id"))
            new, saved, old, out = (use.get(k) or 0 for k in
                                    ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"))
            task["units"] += int(new + saved * 2 + old * 0.1 + out * 5)
            task["reread"] += int(old * 0.1)
            task["context"] = new + saved + old
            task["steps"] += 1
            task["model"] = message.get("model") or ""
        for part in message.get("content") if isinstance(message.get("content"), list) else []:
            if not isinstance(part, dict):
                continue
            if part.get("type") == "tool_use":
                names[part.get("id")] = part.get("name", "")
                head = _head(str((part.get("input") or {}).get("command", "")))
                if head:
                    task["repeats"][head] += 1
            elif part.get("type") == "tool_result":
                task["failed"] += bool(part.get("is_error"))
                task["results"][names.get(part.get("tool_use_id"), "other")] += len(json.dumps(part.get("content"))) // 4
    return task or {}


def cheaper(task: dict) -> list:
    tips, results = [], task.get("results", {})
    if task.get("context", 0) > LONG_CHAT:
        tips.append("Long chat: start a new one for the next task.")
    if results.get("Read", 0) > 15_000:
        tips.append("Big file reads: let the local model summarize long files.")
    if sum(v for k, v in results.items() if "rowser" in k or "chrome" in k or "computer" in k) > 25_000:
        tips.append("Heavy browser use: read page text, screenshot only for looks.")
    if results.get("Bash", 0) + results.get("PowerShell", 0) > 15_000:
        tips.append("Long command output: filter it before it reaches the chat.")
    command, times = (task.get("repeats") or collections.Counter()).most_common(1)[0] if task.get("repeats") else ("", 0)
    if times >= 6:
        tips.append(f"'{command[:30]}' ran {times} times: could be one script.")
    if task.get("failed", 0) >= 4:
        tips.append(f"{task['failed']} commands failed and were retried.")
    if "opus" in task.get("model", "") and 0 < task.get("steps", 0) <= 6:
        tips.append("Small task on Opus: Sonnet would have done.")
    return tips


def record(payload: dict) -> str:
    """Log the task that just finished; returns a line for the person when there is something worth saying."""
    path = Path(payload.get("transcript_path") or "")
    if not path.is_file():
        return ""
    task = last_task(path)
    if not task.get("steps"):
        return ""
    tips = cheaper(task)
    entry = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "session": str(payload.get("session_id", ""))[:8],
             **{k: task[k] for k in ("asked", "units", "reread", "context", "steps", "model")}, "tips": tips}
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as log:
        log.write(json.dumps(entry) + "\n")
    if task["context"] <= LONG_CHAT:
        return ""
    return (f"This chat now carries about {task['context'] // 1000}k tokens, re-read on every step. "
            "For a new task, start a new chat.")


HANDOFF = ("This chat is over 150k tokens of context. Record what is done, what is not done and the files changed in the "
           "project's WORKLOG.md, then suggest that the person start a new chat.")


def capture_tools(payload: dict) -> None:
    """Scripts this chat wrote become tools, or are listed with why not (project-toolkit/tools/toolbox.py)."""
    root = Path(os.environ.get("DSM_ROOT") or Path.home() / "Documents" / "DSM Agentic Code")
    tools = root / "project-toolkit" / "tools"
    if not payload.get("transcript_path") or not (tools / "toolbox.py").is_file():
        return
    try:
        sys.path.append(str(tools))
        import toolbox

        toolbox.capture(Path(payload["transcript_path"]))
    except Exception:  # keeping a tool must never stop the rest of the hook
        pass


def stop(payload: dict) -> dict:
    """The Stop hook's answer. Once per long chat it also sends the chat one more step, to write its handoff."""
    here = Path(__file__).resolve()  # installed: app/icm-actuator; in the setup folder: beside orchestrator
    sys.path[:0] = [str(here.parents[1] / "icm-actuator"), str(here.parents[2] / "icm-actuator")]
    try:
        from icm_actuator import activity
        activity.chat_ended(str(payload.get("session_id") or ""))  # Live view
    except ImportError:
        pass
    capture_tools(payload)
    message = record(payload)
    if not message:
        return {}
    answer = {"systemMessage": message}
    session, told = str(payload.get("session_id", "")), LOG.parent / "handoffs.txt"
    # without a session id "once" cannot be kept; while another stop hook is continuing the chat, wait for the next stop
    if session and not payload.get("stop_hook_active"):
        if not told.is_file() or session not in told.read_text(encoding="utf-8").splitlines():
            with told.open("a", encoding="utf-8") as marks:
                marks.write(session + "\n")
            answer.update(decision="block", reason=HANDOFF)
    return answer


def learned(window: int = 20, at_least: int = 3) -> list:
    tasks = recent(window)
    return [advice for mark, advice in LESSONS
            if sum(any(mark in tip for tip in task.get("tips", [])) for task in tasks) >= at_least]


def notes(payload: dict) -> str:
    advice = learned()
    learnt = "Learned from recent tasks here (advice only; do the job fully):\n- " + "\n- ".join(advice) if advice else ""
    return "\n\n".join(part for part in (project_notes(payload), learnt) if part)


def project_notes(payload: dict) -> str:
    """The project's WORKLOG.md, word for word, for a new or just-summarized chat."""
    start = Path(payload.get("cwd") or os.getcwd())
    for folder in [start, *start.parents][:4]:
        path = folder / "WORKLOG.md"
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace")
            cut = "\n[cut here: read the file for older entries]" if len(text) > NOTES_LIMIT else ""
            return (f"Project notes, exact from {path}. Where a chat summary disagrees, these win. "
                    f"Keep the file current.\n\n{text[:NOTES_LIMIT]}{cut}")
    return ""


def week(today: float = 0) -> dict:
    """Numbers only, for the dashboard tile: the last 7 days of finished tasks on this computer."""
    since = time.strftime("%Y-%m-%d", time.localtime((today or time.time()) - 6 * 86400))
    try:
        lines = LOG.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    tasks = {}
    for line in lines:
        try:
            entry = json.loads(line)
            if entry["at"][:10] >= since:  # a task that stopped twice counts once, with its latest figures
                tasks[(entry["session"], entry["asked"])] = (int(entry["units"]), int(entry["context"]))
        except (ValueError, KeyError, TypeError):
            continue
    return {"tasks": len(tasks), "units": sum(u for u, _ in tasks.values()),
            "long": sum(c > LONG_CHAT for _, c in tasks.values())}


def recent(limit: int = 12) -> list:
    """The newest tasks first. A task that stopped more than once keeps only its latest line."""
    try:
        lines = LOG.read_text(encoding="utf-8").splitlines()[-200:]
    except OSError:
        return []
    latest = {}
    for line in lines:
        try:
            entry = json.loads(line)
            key = (entry["session"], entry["asked"])
        except (ValueError, KeyError, TypeError):
            continue
        latest.pop(key, None)
        latest[key] = entry
    return list(latest.values())[::-1][:limit]


if __name__ == "__main__":
    try:
        if "notes" in sys.argv[1:]:
            sys.stdout.buffer.write(notes(json.load(sys.stdin)).encode("utf-8"))
            sys.exit(0)
        answer = stop(json.load(sys.stdin))
        if answer:
            print(json.dumps(answer))
    except Exception:  # a broken check must never stop a chat
        pass
