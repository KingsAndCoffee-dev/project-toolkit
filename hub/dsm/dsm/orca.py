"""Orca bridge: DSM stays in charge, Orca runs the agents. Everything goes through Orca's own command line."""
from __future__ import annotations

import json
import os
import re
import secrets
from pathlib import Path
from typing import Any, Dict

AGENTS = ("claude", "codex")
QUIET = {"DO_NOT_TRACK": "1", "ORCA_TELEMETRY_DISABLED": "1"}


def find_orca() -> str:
    found = os.environ.get("DSM_ORCA") or os.path.expandvars(r"%LOCALAPPDATA%\Programs\Orca\resources\bin\orca.exe")
    return found if Path(found).is_file() else ""


def call(*args: str, timeout: int = 120) -> Dict[str, Any]:
    """One Orca command; returns its result, or raises ValueError with Orca's own reason."""
    from .caps import _exec  # strips paid API keys, so agents Orca starts from here use signed-in plans only

    exe = find_orca()
    if not exe:
        raise ValueError("Orca is not installed on this computer")
    done = _exec([exe, *args, "--json"], str(Path.home()), timeout=timeout, env_extra=QUIET)
    try:
        data = json.loads(done.stdout)
    except ValueError:
        raise ValueError((done.stderr or done.stdout or "Orca gave no answer")[-600:]) from None
    if not data.get("ok"):
        raise ValueError(str((data.get("error") or {}).get("message") or data.get("error") or "Orca refused")[:600])
    return data.get("result") or {}


def view() -> Dict[str, Any]:
    """What the Agents tab shows."""
    if not find_orca():
        return {"installed": False, "running": False, "rows": []}
    try:
        if not call("status", timeout=30).get("runtime", {}).get("reachable"):
            return {"installed": True, "running": False, "rows": []}
        trees = call("worktree", "ps", timeout=30).get("worktrees", [])
    except (ValueError, OSError) as exc:
        return {"installed": True, "running": False, "rows": [], "error": str(exc)}
    rows = []
    for tree in trees:
        agents = [" ".join(str(a.get(k)) for k in ("agentType", "agent", "state", "status") if a.get(k)) or "agent"
                  for a in tree.get("agents", []) if isinstance(a, dict)]
        rows.append({"project": tree.get("repo", ""), "name": tree.get("displayName", ""), "branch": tree.get("branch", ""),
                     "path": tree.get("path", ""), "status": tree.get("status", ""), "agents": agents,
                     "last": str(tree.get("preview", ""))[-300:]})
    return {"installed": True, "running": True, "rows": rows}


def start() -> Dict[str, Any]:
    call("open", timeout=90)
    return view()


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
    if call("status", timeout=30).get("runtime", {}).get("reachable") is not True:
        call("open", timeout=90)
    known = {os.path.normcase(os.path.abspath(r.get("path", ""))) for r in call("repo", "list").get("repos", [])}
    if os.path.normcase(str(project)) not in known:
        call("repo", "add", "--path", str(project))
    name = "dsm-" + (re.sub(r"[^a-z0-9]+", "-", args["prompt"].lower()).strip("-")[:28].strip("-") or "job") + "-" + secrets.token_hex(2)
    call("worktree", "create", "--repo", f"path:{project}", "--name", name, "--agent", args["agent"],
         "--prompt", args["prompt"], timeout=300)
    return f"Started {args['agent']} in Orca, worktree {name} of {args['path']}. Watch it in the Agents tab or in Orca."
