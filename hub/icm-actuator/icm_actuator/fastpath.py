from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, Optional

from .cartridges import Cartridge, EXPLICIT_RESEARCH_RE

QUOTED_PATH_RE = re.compile(r"['\"]([^'\"]+)['\"]")
BARE_PATH_RE = re.compile(r"(?:^|\s)((?:~/|\./|\.\./|/)[^\s'\"]+)")

READ_RE = re.compile(r"^(?:read|cat|show)(?:\s+me)?(?:\s+the)?(?:\s+file)?\s+.+$")
FILE_TOKEN_RE = re.compile(r"[\w.~:\\/-]*(?:\.[A-Za-z0-9]{1,8}(?![\w.])|[\\/])[\w.~:\\/-]*")


def _read_target(task: str) -> Optional[str]:
    """The file a read request names, or None when it names none."""
    m = QUOTED_PATH_RE.search(task) or BARE_PATH_RE.search(task)
    if m:
        return m.group(1)
    m = FILE_TOKEN_RE.search(task)
    if m:
        return m.group(0)
    parts = task.split()
    return parts[1] if len(parts) == 2 and parts[0].lower() in ("read", "cat") else None


def _extract_path(task: str, default_cwd: Optional[Path] = None) -> str:
    m = QUOTED_PATH_RE.search(task)
    if m:
        return m.group(1)
    m = BARE_PATH_RE.search(task)
    if m:
        return m.group(1)
    return str(default_cwd) if default_cwd else "."


NAMED_DIR_RE = re.compile(r"\b(?:of|in|for)\s+(?:the\s+)?([\w.-]+)(\s+(?:folder|directory|repo|project))?", re.I)
RUN_TESTS_RE = re.compile(r"^(?:please\s+)?run(?:\s+all)?(?:\s+the)?\s+(?:unit\s*)?tests?(?:\s+(?:in|for|of)\s+.+)?$")
FIND_RE = re.compile(r"^(?:find|locate|search\s+for)\s+(?:all\s+)?(?:the\s+)?files?\s+(?:named|called|matching)\s+['\"]?([\w.*?-]+)['\"]?(?:\s+in\s+.+)?$", re.I)


def _named_dir(task: str, cwd: Optional[Path]) -> Optional[str]:
    """The folder a phrase such as 'in the api folder' names, as a full path."""
    base = cwd or Path.cwd()
    for m in NAMED_DIR_RE.finditer(task):
        name, noun = m.group(1), m.group(2)
        if name.lower() in ("this", "the", "current", "my", "a", "."):
            continue
        # "the X folder" that does not exist must fail loudly, not fall back to cwd
        if (base / name).is_dir() or noun:
            return str(base / name)
    return None


def _git_fastpath(lower: str, task: str, registry: Dict[str, Cartridge], cwd: Optional[Path]) -> Optional[Dict[str, Any]]:
    if "git_status" not in registry or registry["git_status"].risk != "safe":
        return None
    repo = _named_dir(task, cwd) or _extract_path(task, cwd)
    mode: Optional[str] = None
    if re.search(r"\b(git\s+diff\s+--name-only|changed\s+files|diff\s+names?)\b", lower):
        mode = "diff_names"
    elif re.search(r"\b(untracked(\s+files?)?|new\s+untracked)\b", lower):
        mode = "untracked"
    elif re.search(r"\b(git\s+status|what'?s\s+changed|whats\s+changed|what\s+changed|dirty\s+files)\b", lower):
        mode = "status"
    elif re.search(r"\b(git\s+diff)\b", lower):
        mode = "diff"
    elif re.search(r"\b(git\s+log|recent\s+commits|commit\s+history)\b", lower):
        mode = "log"
    elif re.search(r"\b(git\s+branch|current\s+branch|which\s+branch)\b", lower):
        mode = "branch"
    if not mode:
        return None
    return {
        "tool": "git_status",
        "args": {"repo_path": repo, "mode": mode},
        "risk": "safe",
        "reason": f"Tier 0 exact fast path matched git_status ({mode}).",
    }


def _line_limit(lower: str) -> Dict[str, int]:
    m = re.search(r"\bfirst\s+(\d+)\s+lines?\b", lower)
    return {"max_lines": int(m.group(1))} if m else {}


def _system_fastpath(lower: str, task: str, registry: Dict[str, Cartridge], cwd: Optional[Path]) -> Optional[Dict[str, Any]]:
    if re.search(r"\b(disk\s+space|free\s+space|disk\s+free)\b", lower) and "disk_free" in registry:
        return {"tool": "disk_free", "args": {"path": _extract_path(task, cwd)}, "risk": "safe",
                "reason": "Tier 0 exact fast path matched disk_free."}
    if RUN_TESTS_RE.match(lower):
        root = Path(_named_dir(task, cwd) or _extract_path(task, cwd))
        if (root / "scripts" / "verify_all.py").is_file():
            tool = "python_verify"
        elif (root / "tests").is_dir():
            tool = "unittest_run"
        else:
            return None
        if tool in registry and registry[tool].risk == "safe":
            return {"tool": tool, "args": {"cwd": str(root)}, "risk": "safe",
                    "reason": f"Tier 0 exact fast path matched {tool}."}
    return None


def _file_fastpath(lower: str, task: str, registry: Dict[str, Cartridge], cwd: Optional[Path]) -> Optional[Dict[str, Any]]:
    if re.match(r"^(?:list\s+files(?:\s+in)?|ls)(?:\s+.+)?$", lower):
        cart = registry.get("file_list")
        if cart and cart.risk == "safe":
            return {
                "tool": "file_list",
                "args": {"path": _extract_path(task, cwd)},
                "risk": "safe",
                "reason": "Tier 0 exact fast path matched file_list.",
            }
    found = FIND_RE.match(task)
    if found:
        cart = registry.get("file_list")
        if cart and cart.risk == "safe":
            return {
                "tool": "file_list",
                "args": {"path": _named_dir(task, cwd) or _extract_path("", cwd), "name": found.group(1), "max_entries": 100},
                "risk": "safe",
                "reason": "Tier 0 exact fast path matched file search.",
            }
    if READ_RE.match(lower):
        cart = registry.get("file_read")
        path_val = _read_target(task.strip())
        if cart and cart.risk == "safe" and path_val:
            return {
                "tool": "file_read",
                "args": {"path": path_val, **_line_limit(lower)},
                "risk": "safe",
                "reason": "Tier 0 exact fast path matched file_read.",
            }
    return None


def _toolkit_fastpath(lower: str, task: str, registry: Dict[str, Cartridge], cwd: Optional[Path]) -> Optional[Dict[str, Any]]:
    if re.search(r"\b(gate\.py\s+--fast|gate\s+--fast|fast\s+gate|run\s+gate|pre-?commit\s+gate)\b", lower):
        for name in ("gate_fast", "tk_gate"):
            cart = registry.get(name)
            if cart and cart.risk == "safe":
                return {
                    "tool": name,
                    "args": {"cwd": _extract_path(task, cwd)},
                    "risk": "safe",
                    "reason": f"Tier 0 exact fast path matched {name}.",
                }
    if re.search(r"\b(read\s+ai[- ]?todo|ai[- ]?todo|my\s+todos?|open\s+tasks)\b", lower):
        cart = registry.get("ai_todo_read")
        if cart and cart.risk == "safe":
            return {
                "tool": "ai_todo_read",
                "args": {"max_lines": 60},
                "risk": "safe",
                "reason": "Tier 0 exact fast path matched ai_todo_read.",
            }
    return None


URL_RE = re.compile(r"\b(?:https?://|localhost\b|127\.0\.0\.1\b)[^\s'\"]*", re.I)
SHOT_RE = re.compile(r"\b(?:screen\s?shots?|screen\s?captures?|pictures? of)\b")
FIT_RE = re.compile(r"\b(?:cut[\s-]?off|clipped|covered|overlap(?:s|ping|ped)?|layout (?:check|fit|problems?)|fits?\b.{0,20}\bscreens?)\b", re.I)
STEPS_RE = re.compile(r"\b(?:click(?:ing)?|press(?:ing)?|open(?:ing)?)\s+(?:on\s+)?(?!each\b|every\b|all\b)(.+)$", re.I)
RESEARCH_RE = re.compile(r"^(?:please\s+)?(?:research|(?:search|look|find\s+tools?)\s+(?:online|(?:on\s+)?the\s+(?:web|internet)|(?:on\s+)?(?:github|hacker\s+news|arxiv)\b))(?:\s+for)?\s+(.+)$", re.I)
TOOL_FIND_RE = re.compile(r"^(?:please\s+)?(?:find\s+(?:me\s+)?(?:a\s+|the\s+)?tools?|(?:which|what)\s+tools?|is\s+there\s+a\s+tool)\s+(?:can\s+|do\s+we\s+have\s+|we\s+have\s+|that\s+)*(?:for\s+|to\s+)?(.+?)\??$", re.I)


def _web_fastpath(lower: str, task: str, registry: Dict[str, Cartridge], cwd: Optional[Path]) -> Optional[Dict[str, Any]]:
    """Screenshots of a named page, an internet tool search, and a look through the tools we have."""
    tool, args = "", {}
    url = URL_RE.search(task)
    if url and (SHOT_RE.search(lower) or FIT_RE.search(lower)):
        address = url.group(0).rstrip(".,")
        rest = (task[: url.start()] + " " + task[url.end():]).strip()
        steps = STEPS_RE.search(task[url.end():])
        every = not steps and re.search(r"\b(?:every|each|all)\b", rest, re.I)
        tool, args = "screenshot", {"url": address if "://" in address else "http://" + address,
                                    "steps": steps.group(1).strip(" .\"'") if steps else "", "every": "--all" if every else ""}
        if FIT_RE.search(lower):
            args.update(fit="--fit", sizes=",".join(re.findall(r"\b\d{3,4}x\d{3,4}\b", rest)) or "375x667,375x812,768x1024,1280x800,1920x1080")
        for key, pattern in (() if "sizes" in args else (("size", r"\b(\d{3,4}x\d{3,4})\b"),)) + (("wait", r"\bwait\s+(\d{2,5})\b"), ("out", r"\b(?:out|into|save to)\s+([\w./\\-]+[/\\][\w./\\-]+)")):
            found = re.search(pattern, rest, re.I)
            if found:
                args[key] = found.group(1).rstrip(".")
    elif RESEARCH_RE.match(task):
        tool, args = "tool_research", {"query": RESEARCH_RE.match(task).group(1)}
    elif TOOL_FIND_RE.match(task):
        tool, args = "tool_find", {"query": TOOL_FIND_RE.match(task).group(1)}
    cart = registry.get(tool)
    if not cart or cart.risk != "safe":
        return None
    return {"tool": tool, "args": args, "risk": "safe", "reason": f"Tier 0 exact fast path matched {tool}."}


TEXT_RE = re.compile(r"^(?:search(?:\s+for)?|grep)\s+(\"[^\"]+\"|'[^']+')(?:\s+in\s+(.+?))?$", re.I)


def match_tier0_fastpath(
    task: str,
    registry: Dict[str, Cartridge],
    cwd: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    """Return a deterministic action dict in 0ms for unambiguous read-only tasks, or None."""
    cleaned = task.strip()
    explicit = EXPLICIT_RESEARCH_RE.match(cleaned)
    if explicit and "tool_research" in registry:  # before the guards: a query may say "write" or "install"
        return {"tool": "tool_research", "args": {"query": " ".join(explicit.group(1).split())}, "risk": "safe",
                "reason": "Explicit research: prefix."}
    if not cleaned or "\n" in cleaned:
        return None
    text = TEXT_RE.match(cleaned)
    if text and "file_list" in registry:  # before the guards: the quoted words may say "write" or hold a "|"
        where = (text.group(2) or "").strip().strip("\"'") or str(cwd or ".")
        return {"tool": "file_list", "args": {"path": where, "contains": text.group(1)[1:-1], "max_entries": 100},
                "risk": "safe", "reason": "Tier 0 exact fast path matched text search."}
    lower = cleaned.lower()
    # Never fast-path tasks that mention writing, deleting, pushing, or shell chaining
    if re.search(r"\b(write|delete|remove|rm|push|commit|install|chmod|mv|copy|cp)\b", lower):
        return None
    if any(meta in cleaned for meta in ("&&", "||", ";", "|", ">", "<")):
        return None

    for matcher in (_web_fastpath, _git_fastpath, _toolkit_fastpath, _system_fastpath, _file_fastpath):
        hit = matcher(lower, cleaned, registry, cwd)
        if hit is not None:
            return hit
    return None
