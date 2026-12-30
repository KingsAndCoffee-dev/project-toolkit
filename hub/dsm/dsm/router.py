"""Turn a request into one capability, cheapest first. Keywords settle the obvious ones; for the rest the caller may
pass `sort` (a small local model) and `scores` (which answers the person kept)."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Tuple

from . import caps

TOOL_NAMES = {"file_read": "file.read", "file_list": "file.list", "git_status": "git.status"}
SYSTEM_RE = re.compile(r"\b(disk space|free space|how many (cores|threads)|system info)\b", re.I)
LOCAL_RE = re.compile(r"^(summari[sz]e|classify|rewrite|extract|title|translate|proofread|categori[sz]e)\b", re.I)
CODE_RE = re.compile(r"\b(code|bug|refactor|implement|failing test|stack trace|function|script)\b", re.I)


DRAFT_RE = re.compile(r"^draft\s*:\s*(.+)$", re.I | re.S)
LOOK_RE = re.compile(r"^look\s*:\s*(.*)$", re.I | re.S)
# A quoted path, or everything up to the first image extension, then the question.
PICTURE_RE = re.compile(r'^(?:"([^"]+)"|(.+?\.(?:png|jpe?g)))(?:\s+(.*))?$', re.I | re.S)
CODER_RE = re.compile(r"^(coder|bigcoder)\s*:\s*(.+)$", re.I | re.S)
NAMED_RE = re.compile(r"^(antigravity|gemini|codex|claude)\s*:\s*(.+)$", re.I | re.S)
RESEARCH_RE = re.compile(r"^(?:research(?:\s*:\s*|\s+)|find (?:me )?(?:a |an )?(?:tool|library|project)s? (?:for|to)\s+)(.+)$", re.I | re.S)


ENOUGH, BETTER = 5, 0.2  # ratings each model needs, and how much higher its kept share must be, before it takes over


def best(default: str, scored: Dict[str, list]) -> str:
    """The default, unless another model the person also pays for is clearly kept more often. Claude is never promoted."""
    def share(cap: str):
        kept, rated = scored.get(cap, [0, 0])
        return kept / rated if rated >= ENOUGH else None

    mine = share(default)
    for cap in ("llm.codex", "llm.antigravity"):
        theirs = share(cap)
        if cap != default and mine is not None and theirs is not None and theirs - mine >= BETTER:
            default, mine = cap, theirs
    return default


ORCA_RE = re.compile(r'^orca(?:\s+(claude|codex))?\s*:\s*(?:"([^"]+)"|(\S+))\s+(.+)$', re.I | re.S)


def kind_of(why: str) -> str:
    """Which scoreboard a routed request belongs to; empty when the person chose the model."""
    return "code" if why.startswith("coding") else "general" if why.startswith(("mid-level", "advanced")) else ""


EDIT_RE = re.compile(r'^edit\s+(codex|antigravity)\s*:\s*(?:"([^"]+)"|(\S+))\s+files=(\S+)\s+(.+)$', re.I)


def route(text: str, sort=None, scores=None) -> Tuple[str, Dict[str, str], str]:
    from icm_actuator.cartridges import load_cartridges
    from icm_actuator.fastpath import match_tier0_fastpath
    import icm_actuator

    text = text.strip()
    draft = DRAFT_RE.match(text)  # first: its test code must not be mistaken for a tool request
    if draft:
        return "llm.draft", {"prompt": draft.group(1)}, "checked draft (needs approval)"
    look = LOOK_RE.match(text)  # also before the tool match: the question may mention files
    if look:
        found = PICTURE_RE.match(look.group(1))
        path = (found.group(1) or found.group(2)) if found else look.group(1)
        question = (found.group(3) or "").strip() if found else ""
        return "llm.vision", {"path": path, "question": question}, "local vision model"
    registry = load_cartridges(Path(icm_actuator.__file__).resolve().parents[1] / "cartridges")
    hit = match_tier0_fastpath(text, registry)
    if hit and hit["tool"] in TOOL_NAMES:
        args = hit["args"]
        return TOOL_NAMES[hit["tool"]], {"path": args.get("path") or args.get("repo_path") or "."}, "actuator tier 0"
    edit = EDIT_RE.match(text)
    if edit:
        program, quoted, plain, files, job = edit.groups()
        return ("team.edit", {"path": quoted or plain, "program": program.lower(), "files": files, "job": job.strip()},
                "team edit (needs approval)")
    handoff = ORCA_RE.match(text)
    if handoff:
        agent, quoted, plain, task = handoff.groups()
        return "orca.agent", {"path": quoted or plain, "agent": (agent or "claude").lower(), "prompt": task.strip()}, "Orca agent (needs approval)"
    coder = CODER_RE.match(text)
    if coder:
        big = "big: " if coder.group(1).lower() == "bigcoder" else ""
        return "llm.coder", {"prompt": big + coder.group(2).strip()}, "local coding model"
    named = NAMED_RE.match(text)
    if named:
        cap = {"claude": "llm.claude", "codex": "llm.codex"}.get(named.group(1).lower(), "llm.antigravity")
        return cap, {"prompt": named.group(2).strip()}, "chosen by name (needs approval)"
    research = RESEARCH_RE.match(text)
    if research:
        return "research.search", {"query": research.group(1).strip()}, "web search (keywords only, starts at once)"
    if SYSTEM_RE.search(text):
        return "sys.info", {}, "plain code"
    if LOCAL_RE.search(text) and len(text) < 6000:
        return "llm.local", {"prompt": text}, "small local model"
    guess = sort(text) if sort else None
    if guess == "small" and len(text) < 6000:
        return "llm.local", {"prompt": text}, "small local model (sorted by the local model)"
    scores = scores or {}
    if guess == "code" or (guess is None and CODE_RE.search(text)):
        return best("llm.codex", scores.get("code", {})), {"prompt": text}, "coding model (needs approval)"
    if caps.find_agy():  # keep Claude's limit for work that asks for it by name
        return best("llm.antigravity", scores.get("general", {})), {"prompt": text}, "mid-level model (needs approval)"
    return "llm.claude", {"prompt": text}, "advanced model (needs approval)"
