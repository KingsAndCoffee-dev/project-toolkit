#!/usr/bin/env python3
"""AGENT HOOKS: turns the rules in AGENTS.md into enforced guards for Claude Code.

    python3 path/to/agent_hooks.py        (Claude Code runs this as a PreToolUse hook; JSON arrives on stdin)

Wire it up with templates/hooks/claude-settings.example.json. It decides, per tool call:
  - DENY   reading secret files (.env, keys, certificates) with any tool
  - DENY   force-pushing, or pushing when the last full gate run did not pass on this exact commit
  - DENY   piping a download into a shell, or approving/removing a library tool or verifying a saved answer (a person's job)
  - ASK    adding a tool to the library
  - ASK    editing an instruction file, gate.json or ROUND-TABLE.md (a person must approve)
Anything else is allowed. It reads stdin and prints one JSON decision; it contacts nothing. Stdlib only.
"""

from __future__ import annotations

import fnmatch
import json
import os
import posixpath
import re
import subprocess
import sys
import time
from pathlib import Path

GATE_MAX_AGE = 3600  # seconds a passing gate run stays valid for a push
SECRET_PATH = re.compile(
    r"(^|[\s/='\"])\.env(\.(?!example|sample|template)[\w-]+)?(?=$|[\s'\";|&)])"
    r"|\.(pem|key|p12|pfx)(?=$|[\s'\";|&)])|(^|[\s/])id_(rsa|ed25519|ecdsa|dsa)(?=$|[\s'\";|&)])"
    r"|(^|[\s/='\"])CREDENTIALS\.txt(?=$|[\s'\";|&)])",
    re.IGNORECASE,
)
PROTECTED = ("design-library/*", "*/design-library/*", ".codex/*", ".gemini/*", "AGENTS.md", "*/AGENTS.md", "CLAUDE.md", "*/CLAUDE.md", "GEMINI.md", "*/GEMINI.md", ".claude/*", ".mcp.json", "*/.mcp.json",
             "gate.json", "ROUND-TABLE.md", "*/ROUND-TABLE.md", "AI-RULES.md", "SHEPHERD.md", "*/SHEPHERD.md", ".toolkit/instruction-hashes.json")
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
READ_TOOLS = {"Read", "Grep", "Glob"}
SHELL_TOOLS = {"Bash", "PowerShell", "Monitor", "mcp__terminal__run_in_terminal"}  # every tool that runs a shell command
# Claude Code keeps worktrees, plans and its own memory under .claude/: judge a file there by its path inside that folder.
AGENT_SPACE = re.compile(r"^(?:.*/)?\.claude/(?:worktrees/[^/]+|plans|projects/[^/]+/memory)/")
ARG = r"(?:\"[^\"]*\"|'[^']*'|\S+)"
PUSH = re.compile(rf"\bgit(?:\.exe)?\s+(?:(?:-[Cc]|--git-dir|--work-tree|--exec-path)(?:\s+|=){ARG}\s+|-\S+\s+)*push\b")
FORCE = re.compile(r"(\s--force(?:-with-lease)?\b|\s-f\b|\s\+\S)")
LIBRARY_PERSON = re.compile(r"library\.py\b[^\n;|&]*\b(approve|remove|on|off)\b")
CACHE_PERSON = re.compile(r"answer_cache\.py\b[^\n;|&]*\bverify\b")
LIBRARY_ADD = re.compile(r"library\.py\b[^\n;|&]*\badd\b")
PERSON_ONLY = re.compile(
    r"instruction_check\.py\b[^\n;|&]*--update-baseline"
    r"|toolkit\.py\b[^\n;|&]*--yes"
    r"|rules_court\.py\b[^\n;|&]*--(approve|auto-apply)"
    r"|enable_hooks\.py\b[^\n;|&]*--(write|remove)"
    r"|house_blend\.py\b[^\n;|&]*--write")
WRITES_PROTECTED = re.compile(
    r"(\b(sed\s+-[a-zA-Z]*i|tee|cp|mv|rm|truncate|perl\s+-[a-zA-Z]*i|ed)\b[^\n;|&]*|>>?\s*)"
    r"(\S*(AGENTS|CLAUDE|GEMINI|AI-RULES|ROUND-TABLE|SHEPHERD)\.md|\S*\.(claude|codex|gemini)/(?!(?!\S*\.\.)worktrees/[^/\s]+/)\S+|\S*\.mcp\.json|\S*design-library/\S+|\S*gate\.json|\S*instruction-hashes\.json)")
PS_WRITES_PROTECTED = re.compile(
    r"\b(set-content|add-content|clear-content|out-file|new-item|remove-item|copy-item|move-item|rename-item|sc|ac|ni|ri|del|copy|move|ren)\b[^\n;|&]*"
    r"((AGENTS|CLAUDE|GEMINI|AI-RULES|ROUND-TABLE|SHEPHERD)\.md|\.(claude|codex|gemini)/|\.mcp\.json|design-library/|gate\.json|instruction-hashes\.json)",
    re.IGNORECASE)
PS_PIPE_SHELL = re.compile(r"\b(irm|iwr|invoke-restmethod|invoke-webrequest|curl|wget)\b[^\n]*\|\s*(iex|invoke-expression)\b", re.IGNORECASE)
DESIGN_WRITE = re.compile(r"design_scan\.py\b(?![^\n;|&]*--dry)")  # without --dry it rewrites a design profile
PIPE_SHELL = re.compile(r"(curl|wget)\s[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh\b", re.IGNORECASE)
SHEPHERD_MERGE = re.compile(
    rf"\b(?:git(?:\.exe)?\s+(?:(?:-[Cc]|--git-dir|--work-tree|--exec-path)(?:\s+|=){ARG}\s+|-\S+\s+)*merge|gh(?:\.exe)?\s+pr\s+merge)\b"
)
MAIN_REFSPEC = re.compile(r"(?:^|[:/])(main|master)$")


def _push_targets_main(cmd: str, root: Path) -> bool:
    """True when a git push command targets main/master (explicitly, via --all/--mirror, or via current HEAD)."""
    m = PUSH.search(cmd)
    if not m:
        return False
    tail = re.split(r"[;|&`\n]", cmd[m.end():], maxsplit=1)[0]
    tokens = [t.strip("\"'") for t in tail.split() if t.strip("\"'")]
    positionals: list[str] = []
    skip_next = False
    for tok in tokens:
        if skip_next:
            skip_next = False
            continue
        if tok in ("--all", "--mirror"):
            return True
        if tok in ("-o", "--push-option", "--repo", "--receive-pack", "--exec"):
            skip_next = True
            continue
        if tok.startswith("-"):
            continue
        positionals.append(tok)
    refspecs = positionals[1:] if len(positionals) >= 2 else []
    if refspecs:
        return any(MAIN_REFSPEC.search(r.lstrip("+")) for r in refspecs)
    c_match = re.search(rf"\bgit(?:\.exe)?\s+.*?-C(?:\s+|=)({ARG})\b", cmd[:m.end()])
    target_root = Path(c_match.group(1).strip("\"'")) if c_match else root
    head = subprocess.run(["git", "-C", str(target_root), "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True)
    return head.returncode == 0 and head.stdout.strip() in ("main", "master")


def _decide_raw(event: dict, cwd: Path | None = None, now: float | None = None, unattended: bool = False) -> tuple[str, str]:
    """Return ("allow" | "ask" | "deny", reason)."""
    tool, args = event.get("tool_name", ""), event.get("tool_input") or {}
    root = Path(args.get("cwd") or event.get("cwd") or cwd or ".")  # a new terminal tab names its own folder
    if tool in READ_TOOLS | EDIT_TOOLS:
        target = str(args.get("file_path") or args.get("path") or args.get("pattern") or "")
        if not (tool == "Grep" and not args.get("path")):  # a bare Grep pattern is a regex, not a Windows path
            target = target.replace("\\", "/")
        if tool in READ_TOOLS and SECRET_PATH.search(target):
            return "deny", f"{target} looks like a secret file. Tell the person you need it instead of reading it."
        if tool in EDIT_TOOLS:
            rel = AGENT_SPACE.sub("", posixpath.normpath(target))
            for pattern in PROTECTED:
                if fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(Path(rel).name, pattern) or fnmatch.fnmatch(rel, "*/" + pattern):
                    return "ask", f"{Path(rel).name} steers agents or the gate; a person must approve this edit."
        return "allow", ""
    if tool not in SHELL_TOOLS:
        return "allow", ""
    cmd = str(args.get("command", ""))
    if tool == "PowerShell":
        cmd = cmd.replace("\\", "/")  # .\.env and .claude\settings.json are paths here, not escapes
    if SECRET_PATH.search(cmd):
        return "deny", "This command touches a secret file (.env, key or certificate). Ask the person instead."
    if PIPE_SHELL.search(cmd) or PS_PIPE_SHELL.search(cmd):
        return "deny", "Piping a download into a shell is not allowed."
    if LIBRARY_PERSON.search(cmd):
        return "deny", "Approving or removing a library tool is a person's job. Tell the person to run it themselves."
    if CACHE_PERSON.search(cmd):
        return "deny", "Marking a saved answer as verified is a person's job. An AI must not vouch for its own answers."
    if PERSON_ONLY.search(cmd):
        return "deny", "This approves or rewrites the rules that steer agents. That is a person's job; tell the person to run it."
    if DESIGN_WRITE.search(cmd):
        return "ask", "design_scan.py without --dry rewrites a design profile; a person must approve it."
    if WRITES_PROTECTED.search(cmd) or (tool == "PowerShell" and PS_WRITES_PROTECTED.search(cmd)):
        return "ask", "This command changes a file that steers agents or the gate; a person must approve it."
    if LIBRARY_ADD.search(cmd):
        return "ask", "This downloads or copies a new tool into the library; a person should approve it."
    if unattended and SHEPHERD_MERGE.search(cmd):
        return "deny", "[Shepherd unattended] Merging branches or PRs requires human approval."
    if PUSH.search(cmd):
        if FORCE.search(cmd):
            return "deny", "Force-pushing is not allowed."
        if unattended and _push_targets_main(cmd, root):
            return "deny", "[Shepherd unattended] Pushing directly to main/master is forbidden. Use an auto/shepherd-* branch and Draft PR."
        return push_decision(root, now if now is not None else time.time())
    return "allow", ""


def decide(event: dict, cwd: Path | None = None, now: float | None = None, unattended: bool | None = None) -> tuple[str, str]:
    """Return ("allow" | "ask" | "deny", reason)."""
    is_unattended = (os.environ.get("SHEPHERD_UNATTENDED") == "1") if unattended is None else unattended
    verdict, reason = _decide_raw(event, cwd=cwd, now=now, unattended=is_unattended)
    if verdict == "ask" and is_unattended:
        return "deny", f"[Shepherd unattended] Requires human approval: {reason}"
    return verdict, reason


def find_gate_root(start: Path) -> Path | None:
    """The nearest folder at or above `start` that has a gate.json (a session may start in a subfolder)."""
    start = start.resolve()
    for folder in (start, *start.parents):
        if (folder / "gate.json").is_file():
            return folder
    return None


def push_decision(root: Path, now: float) -> tuple[str, str]:
    found = find_gate_root(root)
    if found is None:
        return "allow", ""  # no gate configured; nothing to enforce
    root = found
    marker = root / ".toolkit" / "last-gate.json"
    try:
        info = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "deny", "No gate run recorded. Run tools/gate.py (the full gate) before pushing."
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if not (info.get("full") and info.get("passed")):
        return "deny", "The last gate run did not fully pass. Fix it and run the full gate again."
    if info.get("head") != head or info.get("dirty"):
        return "deny", "The passing gate run was not on this exact commit. Commit, then run the full gate again."
    if now - float(info.get("time", 0)) > GATE_MAX_AGE:
        return "deny", "The passing gate run is over an hour old. Run the full gate again."
    return "allow", ""


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except ValueError:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                  "permissionDecisionReason": "agent_hooks.py could not read the tool call."}}))
        return 0  # fail closed
    verdict, reason = decide(event)
    if verdict == "ask" and os.environ.get("SHEPHERD_UNATTENDED") == "1":
        verdict = "deny"
        reason = f"[Shepherd unattended] Requires human approval: {reason}"
    if verdict != "allow":
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": verdict,
                                                  "permissionDecisionReason": reason}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
