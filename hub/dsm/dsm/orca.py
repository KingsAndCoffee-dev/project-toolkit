"""Orca bridge: DSM stays in charge, Orca runs the agents. Everything goes through Orca's own command line."""
from __future__ import annotations

import json
import os
import re
import secrets
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict

from . import procs

AGENTS = ("claude", "codex")
QUIET = {"DO_NOT_TRACK": "1", "ORCA_TELEMETRY_DISABLED": "1"}
HANDLE = re.compile(r"term_[0-9a-f-]{1,64}")
STARTING = threading.Lock()
# The only key presses the Agents screen may send, as the bytes a terminal expects.
KEYS = {"up": "\x1b[A", "down": "\x1b[B", "left": "\x1b[D", "right": "\x1b[C", "enter": "\r", "esc": "\x1b", "stop": "\x03"}


def find_orca() -> str:
    found = os.environ.get("DSM_ORCA") or os.path.expandvars(r"%LOCALAPPDATA%\Programs\Orca\resources\bin\orca.exe")
    return found if Path(found).is_file() else ""


def call(*args: str, timeout: int = 120) -> Dict[str, Any]:
    """One Orca command; returns its result, or raises ValueError with Orca's own reason."""
    from .caps import _exec  # strips paid API keys, so agents Orca starts from here use signed-in plans only

    exe = find_orca()
    if not exe:
        raise ValueError("Orca is not installed on this computer")
    with procs.using(None):  # Orca's own program must not be ended with one job: it serves every window
        done = _exec([exe, *args, "--json"], str(Path.home()), timeout=timeout, env_extra=QUIET)
    try:
        data = json.loads(done.stdout)
    except ValueError:
        raise ValueError((done.stderr or done.stdout or "Orca gave no answer")[-600:]) from None
    if not data.get("ok"):
        raise ValueError(str((data.get("error") or {}).get("message") or data.get("error") or "Orca refused")[:600])
    return data.get("result") or {}


def reachable() -> bool:
    return (call("status", timeout=30).get("runtime") or {}).get("reachable") is True


def spawn_server() -> None:
    """Orca with no window, listening on this computer only and with phone pairing off."""
    from .caps import plan_env

    path = plan_env(QUIET)
    path["PATH"] = path.get("PATH", "").replace('"', "")  # one stray quote hides node from agents' launchers
    subprocess.Popen([find_orca(), "serve", "--bind", "127.0.0.1", "--no-pairing"], cwd=str(Path.home()), env=path,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                     | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))


def ensure() -> None:
    """Orca running, starting it hidden if needed. Never opens Orca's window."""
    if reachable():
        return
    with STARTING:
        if reachable():
            return
        spawn_server()
        for _ in range(45):
            if reachable():
                return
            time.sleep(1)
    raise ValueError("Orca did not start. Open it once to finish its first-run setup, then try again.")


def _same(path: str) -> str:
    return os.path.normcase(os.path.normpath(path or ""))


def _busy(terminal: Dict[str, Any]) -> bool:
    """Printed something in the last few seconds: an agent that is working redraws its screen all the time."""
    return time.time() - (terminal.get("lastOutputAt") or 0) / 1000 < 8


SETTLE = 5.0  # seconds a closed window may take to disappear


def view() -> Dict[str, Any]:
    """What the Agents screen shows: every workspace with its terminals, live ones first."""
    if not find_orca():
        return {"installed": False, "running": False, "rows": []}
    try:
        ensure()
        trees = call("worktree", "ps", timeout=30).get("worktrees", [])
        terminals = call("terminal", "list", timeout=30).get("terminals", [])
    except (ValueError, OSError) as exc:
        return {"installed": True, "running": False, "rows": [], "error": str(exc)}
    rows = []
    for tree in trees:
        mine = [{"handle": t.get("handle", ""), "title": str(t.get("title") or "terminal")[:80], "live": bool(t.get("connected")),
                 "busy": bool(t.get("connected")) and _busy(t), "last": (t.get("lastOutputAt") or 0) / 1000}
                for t in terminals if _same(t.get("worktreePath")) == _same(tree.get("path"))]
        rows.append({"project": tree.get("repo", ""), "name": tree.get("displayName", ""), "branch": tree.get("branch", ""),
                     "path": tree.get("path", ""), "status": tree.get("status", ""),
                     "terminals": sorted(mine, key=lambda t: not t["live"])})
    return {"installed": True, "running": True, "rows": rows}


def start() -> Dict[str, Any]:
    ensure()
    return view()


def act(body: Dict[str, Any]) -> Dict[str, Any]:
    """One thing the person did on the Agents screen. Only their own page reaches this."""
    do = body.get("do")
    if do == "new":
        path = str(body.get("path", ""))
        ensure()
        if _same(path) not in {_same(t.get("path")) for t in call("worktree", "ps", timeout=30).get("worktrees", [])}:
            raise ValueError("That is not one of Orca's workspaces.")
        def windows() -> set:
            return {t.get("handle") for t in call("terminal", "list", timeout=30).get("terminals", [])
                    if _same(t.get("worktreePath")) == _same(path)}

        before = windows()
        made = call("terminal", "create", "--worktree", f"path:{path}", timeout=90)
        handle = (made.get("terminal") or {}).get("handle", "")
        # Orca sometimes brings back a second window of its own with the new one: one press means one window.
        time.sleep(2)
        for extra in windows() - before - {handle} if handle else ():
            call("terminal", "close", "--terminal", extra, "--tab", timeout=30)
        return {"handle": handle}
    handle = str(body.get("handle", ""))
    if not HANDLE.fullmatch(handle) or do not in ("read", "send", "key", "close"):
        raise ValueError("Nothing to do with that.")
    if do == "key":
        press = KEYS.get(str(body.get("key", "")))
        if not press:
            raise ValueError("That key cannot be sent.")
        call("terminal", "send", "--terminal", handle, "--text", press, timeout=30)
        return {"ok": True}
    if do == "read":
        got = call("terminal", "read", "--terminal", handle, "--screen", "--limit", "200", timeout=30).get("terminal", {})
        return {"status": got.get("status", ""), "lines": [str(line) for line in got.get("tail", [])][-200:]}
    if do == "send":
        text = str(body.get("text", ""))
        if not text.strip() or len(text) > 4000:
            raise ValueError("Type something to send, up to 4000 characters.")
        call("terminal", "send", "--terminal", handle, "--text", text, "--enter", timeout=30)
    else:
        call("terminal", "close", "--terminal", handle, "--tab", timeout=30)
        until = time.time() + SETTLE
        while any(t.get("handle") == handle and t.get("connected") for t in call("terminal", "list", timeout=30).get("terminals", [])):
            if time.time() > until:  # say so rather than claim it stopped
                raise ValueError("Orca says that window is still running. Close it in Orca itself.")
            time.sleep(0.3)
    return {"ok": True}


def check(args: Dict[str, str]) -> str:
    if args["agent"] not in AGENTS:
        return f"agent must be one of: {', '.join(AGENTS)}"
    if not args["prompt"].strip():
        return "say what the agent should do"
    return ""


def send(args: Dict[str, str], root: Path) -> str:
    """Give one approved task to a new agent in its own worktree, so the project's own files are left alone."""
    from .caps import inside

    project = inside(root, args["path"])
    if not (project / ".git").exists():
        raise ValueError(f"{args['path']} is not a git project; Orca needs one to make a separate copy for the agent")
    ensure()
    known = {os.path.normcase(os.path.abspath(r.get("path", ""))) for r in call("repo", "list").get("repos", [])}
    if os.path.normcase(str(project)) not in known:
        call("repo", "add", "--path", str(project))
    name = "dsm-" + (re.sub(r"[^a-z0-9]+", "-", args["prompt"].lower()).strip("-")[:28].strip("-") or "job") + "-" + secrets.token_hex(2)
    call("worktree", "create", "--repo", f"path:{project}", "--name", name, "--agent", args["agent"],
         "--prompt", args["prompt"], timeout=300)
    return f"Started {args['agent']} in Orca, worktree {name} of {args['path']}. Watch it on the Agents screen."
