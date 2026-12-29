"""PreToolUse hook: plain git status, file reads and searches go to the actuator (free) instead of the paid model's tools.

Only what the actuator can do instead is blocked, and every block says what to do. Anything compound (pipes, chaining,
redirects), regex searches, partial reads (needed before an edit) and pictures pass. Nothing is blocked while the
actuator is down, or when ~/.dsm-orchestrator/force_off exists. Any failure in here allows the call. Stdlib only.
"""
from __future__ import annotations

import json
import os
import re
import socket
import sys
from pathlib import Path

NO_ACTUATOR = {"claude-code-guide", "statusline-setup", "web-fetch"}  # subagent types that cannot call it
NOT_TEXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".pdf", ".ipynb")
MOST_LINES = 400  # a longer "partial" read is a whole read
PLAIN = [
    (re.compile(r"git(\s+-C\s+Q)?\s+status(\s+(-\S+))*$"), "git status"),
    (re.compile(r"(cat|type|Get-Content|gc)(\s+-(Raw|Path|LiteralPath|n))*\s+(Q|[^-\s]\S*)$", re.I), "read file <path>"),
    (re.compile(r"(grep|rg|Select-String)\s.+$", re.I), 'search for "<text>" in <path>  (a regex: use the Grep tool)'),
    (re.compile(r"find\s+(?!.*-(delete|exec|execdir|ok)\b).*-i?name\s.+$"), "find files named <pattern> in <folder>"),
]


def plain_command(command: str) -> str | None:
    """The actuator request for a single read-only command, or None."""
    text = re.sub(r"\"[^\"]*\"|'[^']*'", "Q", command.strip())
    text = re.sub(r"\s*2>(&1|/dev/null|\$null)", "", text)
    text = re.sub(r"^(cd|Set-Location)\s+(Q|[^\s;&|]+)\s*(&&|;)\s*", "", text)
    if re.search(r"[|;&<>`\n]|\$\(", text):
        return None
    return next((ask for pattern, ask in PLAIN if pattern.match(text)), None)


def instead(tool: str, args: dict) -> str | None:
    """What to ask the actuator for, or None to let the call through."""
    if tool in ("Bash", "PowerShell"):
        return plain_command(str(args.get("command", "")))
    if tool == "Read":
        path = str(args.get("file_path", ""))
        limit = args.get("limit")
        if path.lower().endswith(NOT_TEXT) or (limit and int(limit) <= MOST_LINES):
            return None
        return f"read file {path}  (to edit it: Read again with offset and limit, {MOST_LINES} lines at most)"
    if tool == "Grep" and re.fullmatch(r"[\w \-=:,'/]+", str(args.get("pattern", ""))):
        return f'search for "{args["pattern"]}" in {args.get("path") or "<folder>"}'
    if tool == "Glob" and re.fullmatch(r"(\*\*/)?[\w.*?\-]+", str(args.get("pattern", ""))):
        return f"find files named {args['pattern'].split('/')[-1]} in {args.get('path') or '<folder>'}"
    return None


def actuator_up() -> bool:
    try:
        with socket.create_connection(("127.0.0.1", int(os.environ.get("ICM_PORT", "9931"))), timeout=0.3):
            return True
    except OSError:
        return False


def main() -> None:
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        if event.get("agent_type") in NO_ACTUATOR or (Path.home() / ".dsm-orchestrator" / "force_off").exists():
            return
        ask = instead(event.get("tool_name", ""), event.get("tool_input") or {})
        if not ask or not actuator_up():
            return
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": (
            f"[TOOLS FIRST] The actuator does this for free. Call mcp__royal-roast-toolkit__toolkit_actuator "
            f"(action 'run', or 'batch' for several) with cwd set to the project and task: {ask}")}}))
    except Exception:  # a broken guard must never stop work
        return


if __name__ == "__main__":
    main()
