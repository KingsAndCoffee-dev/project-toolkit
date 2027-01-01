#!/usr/bin/env python3
"""ENABLE HOOKS: turns the toolkit on for Claude Code, once, so every new prompt starts with it already working.

CONTACTS: nothing. It edits one settings file on this computer.

    python3 toolkit/tools/enable_hooks.py              show what would change (changes nothing)
    python3 toolkit/tools/enable_hooks.py --write      add the hooks to <project>/.claude/settings.json
    python3 toolkit/tools/enable_hooks.py --agent codex|gemini|all   do the same for Codex or Gemini CLI (prompt hook)
    python3 toolkit/tools/enable_hooks.py --write --user   use your home-folder settings instead (every project)
    python3 toolkit/tools/enable_hooks.py --remove [--user]  take them out again

It only adds or removes its own entries and leaves everything else in the file alone. Running it twice changes nothing.
Settings files steer agents, so a person runs this, not an AI (agent_hooks.py asks before an AI touches .claude/, .codex/ or .gemini/).
Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
TOOL_NAMES = ("agent_hooks.py", "lookup_hook.py", "prompt_hook.py", "instruction_check.py", "nano_actuator.py")
AGENTS = ("claude", "codex", "gemini")
LABEL = {"claude": "Claude Code", "codex": "Codex", "gemini": "Gemini CLI"}

# (event, matcher, script) for each agent. Codex and Gemini get the prompt hook; the guards use Claude Code's tool names.
WIRING = {
    "claude": [
        ("PreToolUse", "Read|Grep|Glob|Edit|Write|MultiEdit|NotebookEdit|Bash|PowerShell|Monitor|mcp__terminal__run_in_terminal", "agent_hooks.py"),
        ("PreToolUse", "WebSearch", "lookup_hook.py"),
        ("PostToolUse", "WebSearch", "lookup_hook.py"),
        ("UserPromptSubmit", None, "prompt_hook.py"),
        ("SessionStart", None, "instruction_check.py"),
        ("SessionStart", None, "nano_actuator.py"),
    ],
    "codex": [
        ("UserPromptSubmit", None, "prompt_hook.py"),
        ("SessionStart", None, "nano_actuator.py"),
    ],
    "gemini": [
        ("BeforeAgent", None, "prompt_hook.py"),
        ("SessionStart", None, "nano_actuator.py"),
    ],
}


def settings_path(agent: str, project: Path | None) -> Path:
    """Where each agent reads hooks: the project (project given) or the person's own home folder (project None)."""
    home = Path.home()
    if agent == "claude":
        return (project or home) / ".claude" / "settings.json"
    if agent == "codex":
        return (project / ".codex" / "hooks.json") if project else Path(os.environ.get("CODEX_HOME") or home / ".codex") / "hooks.json"
    return (project or home) / ".gemini" / "settings.json"


def python_cmd() -> str:
    """The interpreter to write into a hook. Windows has no reliable `python3` (it is often a Store stub that does nothing),
    so there the exact Python that ran this tool is written in; elsewhere `python3` is correct and portable."""
    if os.name == "nt":
        return f'"{sys.executable.replace(chr(92), "/")}"'
    return "python3"


def command_for(agent: str, script: str, project: Path | None) -> str:
    path = TOOLS / script
    py = python_cmd()
    if project is not None:
        try:
            rel = path.relative_to(project.resolve()).as_posix()
            if agent == "claude":
                return f'{py} "$CLAUDE_PROJECT_DIR/{rel}"'  # still works when Claude starts in a subfolder
            return f'{py} "$(git rev-parse --show-toplevel)/{rel}"'  # Codex's own documented pattern; works from subfolders
        except ValueError:
            pass
    return f'{py} "{path.as_posix()}"'


def owned(hook: dict) -> bool:
    return any(name in str(hook.get("command", "")) for name in TOOL_NAMES)


def make_hook(agent: str, script: str, project: Path | None) -> dict:
    hook = {"type": "command", "command": command_for(agent, script, project)}
    if agent == "gemini":
        hook["name"] = "toolkit-" + script.removesuffix(".py").replace("_", "-")
    return hook


def plan(settings: dict, agent: str, project: Path | None) -> dict:
    """Return a copy of `settings` with this agent's toolkit hooks present exactly once."""
    out = json.loads(json.dumps(settings))
    hooks = out.setdefault("hooks", {})
    for event, matcher, script in WIRING[agent]:
        # a hook wired under an older matcher moves to the current one instead of running twice
        stale = [b for b in hooks.get(event, []) if b.get("matcher") != matcher
                 and any(owned(h) and script in str(h.get("command", "")) for h in b.get("hooks", []))]
        for b in stale:
            b["hooks"] = [h for h in b["hooks"] if not (owned(h) and script in str(h.get("command", "")))]
            if not b["hooks"]:
                hooks[event].remove(b)
        blocks = hooks.setdefault(event, [])
        block = next((b for b in blocks if b.get("matcher") == matcher), None)
        if block is None:
            block = {"hooks": []} if matcher is None else {"matcher": matcher, "hooks": []}
            blocks.append(block)
        block["hooks"] = [h for h in block.get("hooks", []) if not (owned(h) and script in str(h.get("command", "")))]
        block["hooks"].append(make_hook(agent, script, project))
    return out


def strip(settings: dict) -> dict:
    out = json.loads(json.dumps(settings))
    hooks = out.get("hooks", {})
    for event in list(hooks):
        kept = []
        for block in hooks[event]:
            block["hooks"] = [h for h in block.get("hooks", []) if not owned(h)]
            if block["hooks"]:
                kept.append(block)
        if kept:
            hooks[event] = kept
        else:
            del hooks[event]
    if not hooks:
        out.pop("hooks", None)
    return out


def is_on(agent: str, project: Path | None) -> bool:
    """True when every toolkit hook for this agent is already in its settings file."""
    try:
        current = load(settings_path(agent, project))
    except ValueError:
        return False
    return plan(current, agent, project) == current


def load(path: Path) -> dict:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def find_project(start: Path) -> Path:
    start = start.resolve()
    for folder in (start, *start.parents):
        if (folder / ".git").exists() or (folder / ".claude").is_dir():
            return folder
    return start


def change(agent: str, project: Path | None, on: bool, write: bool) -> tuple[int, list[str]]:
    """Turn one agent on or off. Returns (exit code, lines to print)."""
    target = settings_path(agent, project)
    try:
        before = load(target)
    except ValueError:
        return 1, [f"Status: fail: {target} is not valid JSON; fix or move it first. Nothing was changed."]
    after = plan(before, agent, project) if on else strip(before)
    if after == before:
        return 0, [f"{LABEL[agent]}: nothing to change in {target}"]
    lines = [f"{'Adding the toolkit to' if on else 'Removing the toolkit from'} {target} ({LABEL[agent]}):"]
    for event, blocks in after.get("hooks", {}).items() if on else before.get("hooks", {}).items():
        for block in blocks:
            lines += [f"  {event:17} {h['command']}" for h in block["hooks"] if owned(h)]
    if write:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(after, indent=2) + "\n", encoding="utf-8")
    return 0, lines


# ---------------------------------------------------------------- MCP: let the AI ask the toolkit directly (mcp_server.py)

MCP_NAME = "royal-roast-toolkit"
MCP_AGENTS = ("claude", "gemini")  # Codex keeps MCP servers in its own config.toml; see codex_mcp_hint()


def mcp_path(agent: str, project: Path) -> Path:
    return project / ".mcp.json" if agent == "claude" else settings_path("gemini", project)


def mcp_entry(project: Path) -> dict:
    py = Path(sys.executable).as_posix() if os.name == "nt" else "python3"
    return {"command": py, "args": [(TOOLS / "mcp_server.py").as_posix()], "env": {"TOOLKIT_ROOT": project.resolve().as_posix()}}


def mcp_plan(settings: dict, project: Path, on: bool) -> dict:
    out = json.loads(json.dumps(settings))
    servers = out.setdefault("mcpServers", {})
    if on:
        servers[MCP_NAME] = mcp_entry(project)
    else:
        servers.pop(MCP_NAME, None)
        if not servers:
            out.pop("mcpServers", None)
    return out


def mcp_is_on(agent: str, project: Path) -> bool:
    try:
        return load(mcp_path(agent, project)).get("mcpServers", {}).get(MCP_NAME) == mcp_entry(project)
    except ValueError:
        return False


def codex_mcp_hint(project: Path) -> str:
    return f'codex mcp add {MCP_NAME} --env TOOLKIT_ROOT="{project.resolve().as_posix()}" -- {"python" if os.name == "nt" else "python3"} "{(TOOLS / "mcp_server.py").as_posix()}"'


def mcp_change(agent: str, project: Path, on: bool, write: bool) -> tuple[int, list[str]]:
    if agent not in MCP_AGENTS:
        return 0, [f"{LABEL[agent]}: run this once yourself: {codex_mcp_hint(project)}"]
    target = mcp_path(agent, project)
    try:
        before = load(target)
    except ValueError:
        return 1, [f"Status: fail: {target} is not valid JSON; fix or move it first. Nothing was changed."]
    after = mcp_plan(before, project, on)
    if after == before:
        return 0, [f"{LABEL[agent]}: nothing to change in {target}"]
    if write:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(after, indent=2) + "\n", encoding="utf-8")
    return 0, [f"{'Adding' if on else 'Removing'} the toolkit's MCP server {'to' if on else 'from'} {target} ({LABEL[agent]})"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Turn the toolkit on for Claude Code, Codex and Gemini CLI.")
    parser.add_argument("--agent", choices=[*AGENTS, "all"], default="claude", help="which tool to set up (default: claude)")
    parser.add_argument("--write", action="store_true", help="make the change (default: only show it)")
    parser.add_argument("--remove", action="store_true", help="take the toolkit's hooks out again")
    parser.add_argument("--user", action="store_true", help="use your home-folder settings (every project)")
    parser.add_argument("--mcp", action="store_true", help="set up the MCP server (lets the AI ask the toolkit directly) instead of the hooks")
    parser.add_argument("--folder", type=Path, default=Path("."), help="the project folder (default: here)")
    args = parser.parse_args(argv)
    project = None if args.user else find_project(args.folder)
    code = 0
    if args.mcp:
        if project is None:
            print("Status: fail: the MCP server is set up per project; leave out --user")
            return 1
        for agent in (AGENTS if args.agent == "all" else [args.agent]):
            rc, lines = mcp_change(agent, project, not args.remove, args.write)
            code = code or rc
            print("\n".join(lines))
        print("Status: pass: " + ("done. Start a new session; Claude Code asks you to approve a project's MCP server once." if args.write else "nothing was changed. Add --write to make this change."))
        return code
    for agent in (AGENTS if args.agent == "all" else [args.agent]):
        rc, lines = change(agent, project, not args.remove, args.write)
        code = code or rc
        print("\n".join(lines))
    if code == 0:
        print("Status: pass: " + ("done." if args.write else "nothing was changed. Add --write to make this change."))
        if args.write and not args.remove:
            print("Start a new session and the toolkit is already working. Commit the settings files to use them in cloud sessions too.")
            if args.agent in ("codex", "all"):
                print("Codex asks you to trust a new hook once: open /hooks inside Codex and approve it.")
    return code


if __name__ == "__main__":
    sys.exit(main())
