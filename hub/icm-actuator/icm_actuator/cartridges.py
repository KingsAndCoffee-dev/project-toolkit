from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Tuple

VALID_EXECUTORS = {
    "shell",
    "file_read",
    "file_write",
    "file_list",
    "git",
    "macos_open",
    "macos_shortcut",
    "http",
    "icm_check", "disk_free",
    "template_cmd",
}
VALID_ARG_TYPES = {"string", "integer", "boolean"}
NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
TOKEN_RE = re.compile(r"[a-z0-9_]+")


@dataclass
class ArgSpec:
    name: str
    arg_type: str
    description: str
    required: bool = False
    enum: List[str] | None = None
    default: Any = None


@dataclass
class Cartridge:
    name: str
    summary: str
    executor: str
    risk: str
    keywords: List[str]
    args: Dict[str, ArgSpec] = field(default_factory=dict)
    command_template: List[str] | None = None
    source_path: Path | None = None
    domain: str = "general"

    def compact_spec(self) -> str:
        arg_parts = []
        for k, spec in self.args.items():
            req = " (req)" if spec.required else ""
            if spec.enum:
                hint = "|".join(spec.enum)
            elif "dir" in k or "path" in k or "cwd" in k or "repo" in k:
                hint = "PATH"
            elif spec.arg_type == "integer":
                hint = "INT"
            elif spec.arg_type == "boolean":
                hint = "BOOL"
            else:
                hint = "TEXT"
            arg_parts.append(f"{k}={hint}{req}")
        return f"- {self.name} (risk={self.risk}): {self.summary} | args: {', '.join(arg_parts)}"


def validate_cartridge_dict(data: Dict[str, Any], source: str = "<memory>") -> List[str]:
    errors: List[str] = []
    required_keys = {"name", "summary", "executor", "risk", "keywords", "args"}
    missing = required_keys - set(data.keys())
    if missing:
        errors.append(f"{source}: missing required keys {sorted(missing)}")
        return errors

    if not isinstance(data["name"], str) or not NAME_PATTERN.match(data["name"]):
        errors.append(f"{source}: invalid cartridge name {data['name']!r}")
    if not isinstance(data["summary"], str) or not data["summary"].strip() or len(data["summary"]) > 120:
        errors.append(f"{source}: summary must be 1..120 chars")
    if data["executor"] not in VALID_EXECUTORS:
        errors.append(f"{source}: invalid executor {data['executor']!r}")
    if data["risk"] not in ("safe", "confirm"):
        errors.append(f"{source}: risk must be 'safe' or 'confirm'")
    if not isinstance(data["keywords"], list) or not data["keywords"]:
        errors.append(f"{source}: keywords must be a non-empty list")
    if not isinstance(data["args"], dict):
        errors.append(f"{source}: args must be an object")
        return errors

    for arg_name, spec in data["args"].items():
        if not isinstance(spec, dict):
            errors.append(f"{source}: arg {arg_name!r} must be an object")
            continue
        if spec.get("type") not in VALID_ARG_TYPES:
            errors.append(f"{source}: arg {arg_name!r} invalid type {spec.get('type')!r}")
        if not isinstance(spec.get("description"), str) or not spec["description"].strip():
            errors.append(f"{source}: arg {arg_name!r} needs description")

    return errors


def infer_domain(name: str, executor: str) -> str:
    if name.startswith("royal_roast") or name in ("ai_todo_read", "folder_map_lookup", "graphify_refresh"):
        return "royal_roast"
    if executor in ("file_list", "file_read", "file_write"):
        return "files"
    if executor == "git":
        return "git"
    if executor in ("macos_open", "macos_shortcut", "http"):
        return "web_macos"
    if executor == "icm_check":
        return "icm"
    return "shell"


def load_cartridge(path: Path) -> Cartridge:
    data = json.loads(path.read_text(encoding="utf-8"))
    errors = validate_cartridge_dict(data, source=str(path))
    if errors:
        raise ValueError("; ".join(errors))

    args: Dict[str, ArgSpec] = {}
    for arg_name, spec in data["args"].items():
        args[arg_name] = ArgSpec(
            name=arg_name,
            arg_type=spec["type"],
            description=spec["description"],
            required=bool(spec.get("required", False)),
            enum=list(spec["enum"]) if "enum" in spec else None,
            default=spec.get("default"),
        )

    return Cartridge(
        name=data["name"],
        summary=data["summary"],
        executor=data["executor"],
        risk=data["risk"],
        keywords=[str(k).lower() for k in data["keywords"]],
        args=args,
        command_template=data.get("command_template"),
        source_path=path,
        domain=str(data.get("domain") or infer_domain(data["name"], data["executor"])),
    )


def select_domain_adapter(matched: List[Cartridge], adapters_dir: Path) -> Path | None:
    """Return a hot-swappable domain LoRA GGUF adapter for the top routed domain if present."""
    if not matched or not adapters_dir.exists():
        return None
    domain = matched[0].domain
    candidate = adapters_dir / f"{domain}.gguf"
    return candidate if candidate.exists() else None


def load_cartridges(cartridges_dir: Path) -> Dict[str, Cartridge]:
    registry: Dict[str, Cartridge] = {}
    if not cartridges_dir.exists():
        return registry
    for path in sorted(cartridges_dir.rglob("*.json")):
        cart = load_cartridge(path)
        registry[cart.name] = cart
    return registry


def _tokenize(text: str) -> List[str]:
    return TOKEN_RE.findall(text.lower())


PATH_OR_URL_RE = re.compile(r"(?:https?://\S+|['\"](?:[A-Za-z]:\\|/|~/|\./)[^'\"]+['\"]|[A-Za-z]:\\[^\s'\"]+|(?:/|~/|\./)[A-Za-z0-9_.\-/]+)")


def _strip_paths_for_routing(task: str) -> str:
    """Remove filesystem path segments (like .gemini or icm-actuator) so they never hijack keyword routing."""
    return PATH_OR_URL_RE.sub(" ", task)



SYNONYM_ALIASES: Dict[str, str] = {
    "whats changed": "git status diff changes",
    "what's changed": "git status diff changes",
    "what changed": "git status diff changes",
    "changed files": "git diff status changes",
    "modified files": "git status diff changes",
    "dirty files": "git status changes",
    "untracked files": "git status untracked",
    "new files": "git status untracked",
    "which branch": "git branch",
    "current branch": "git branch",
    "recent commits": "git log",
    "commit history": "git log",
    "last commits": "git log",
    "whats inside": "file list directory",
    "what's inside": "file list directory",
    "show folder": "file list directory",
    "dir listing": "file list directory",
    "open file": "file read",
    "print file": "file read",
    "fast gate": "gate_fast gate fast royal roast",
    "pre-commit": "gate_fast precommit royal roast",
    "precommit": "gate_fast precommit royal roast",
    "todo list": "ai_todo_read todo",
    "my todos": "ai_todo_read todo",
    "open tasks": "ai_todo_read todo",
    "where is project": "folder_map_lookup folder map",
    "find project path": "folder_map_lookup folder map",
}


def load_learned_synonyms(path: Path | None = None) -> Dict[str, str]:
    target = path if path is not None else (Path(__file__).resolve().parent.parent / "data" / "learned_synonyms.json")
    if not target.exists():
        return {}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return {str(k).lower(): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except Exception:
        return {}


def expand_synonyms(task: str, extra_aliases: Dict[str, str] | None = None) -> str:
    """Append canonical routing keywords when everyday phrasing aliases match."""
    lower = task.lower()
    aliases = dict(SYNONYM_ALIASES)
    aliases.update(load_learned_synonyms())
    if extra_aliases:
        aliases.update({k.lower(): v for k, v in extra_aliases.items()})
    extras: List[str] = []
    for phrase, expansion in aliases.items():
        if phrase in lower:
            extras.append(expansion)
    if not extras:
        return task
    return f"{task} {' '.join(extras)}"



OUT_OF_DOMAIN_RE = re.compile(
    r"\b(bank\s+balance|credit\s+card|wire\s+transfer|book\s+a\s+flight|book\s+a\s+hotel|send\s+an?\s+email|order\s+grocer(?:y|ies)|weather\s+forecast)\b",
    re.IGNORECASE,
)

# An explicit "research: ..." prefix is the person's own choice of tool, so no keyword scoring applies.
EXPLICIT_RESEARCH_RE = re.compile(r"^\s*research\s*:\s*(\S.*)$", re.I | re.S)
MACOS_EXECUTORS = ("macos_open", "macos_shortcut")


def usable_here(cart: Cartridge) -> bool:
    return not (sys.platform == "win32" and cart.executor in MACOS_EXECUTORS)


def is_tie(routed: List[Tuple[Cartridge, float]]) -> bool:
    """True when the two best candidates scored the same: there is no winner, so escalate."""
    return len(routed) > 1 and routed[0][1] > 0 and routed[0][1] == routed[1][1]


def route_cartridges(
    task: str,
    registry: Dict[str, Cartridge],
    top_k: int = 3,
    min_score: float = 0.0,
) -> List[Tuple[Cartridge, float]]:
    """Tier 0 zero-token deterministic router returning top_k matching cartridges."""
    if EXPLICIT_RESEARCH_RE.match(task) and "tool_research" in registry:
        return [(registry["tool_research"], 100.0)]
    if min_score > 0.0 and OUT_OF_DOMAIN_RE.search(task):
        return []
    clean_task = expand_synonyms(_strip_paths_for_routing(task))
    query_tokens = _tokenize(clean_task)
    query_set = set(query_tokens)
    scored: List[Tuple[Cartridge, float]] = []

    for cart in registry.values():
        score = 0.0
        # Exact tool name mention is highest signal
        if cart.name in query_set or cart.name.replace("_", " ") in clean_task.lower():
            score += 15.0

        kw_set = set(cart.keywords)
        # Exact keyword matches
        for tok in query_set:
            if tok in kw_set:
                score += 3.0
            else:
                # Prefix / stem partial match (e.g. "listing" -> "list", "files" -> "file")
                for kw in kw_set:
                    if len(tok) >= 4 and len(kw) >= 4 and (tok.startswith(kw) or kw.startswith(tok)):
                        score += 1.5
                        break

        # Summary token overlap
        summary_tokens = set(_tokenize(cart.summary)) - {"the", "and", "for", "from", "with", "local", "into", "that"}
        score += 0.5 * len(query_set & summary_tokens)

        # Path / URL / command hints
        if ("http://" in task or "https://" in task) and cart.executor == "http":
            score += 4.0
        if ("git " in clean_task.lower() or "branch" in query_set or "diff" in query_set) and cart.executor == "git":
            score += 5.0
        if ("check.md" in clean_task.lower() or "icm check" in clean_task.lower() or "status: pass" in clean_task.lower()) and cart.executor == "icm_check":
            score += 6.0

        scored.append((cart, round(score, 2)))

    scored.sort(key=lambda item: (-item[1], item[0].name))
    # A request that best fits a tool this computer lacks gets no weaker stand-in.
    if min_score > 0.0 and scored and scored[0][1] >= min_score and not usable_here(scored[0][0]):
        if not any(usable_here(c) and s >= scored[0][1] for c, s in scored):
            return []
    scored = [item for item in scored if usable_here(item[0])]
    matched = [item for item in scored if item[1] >= max(min_score, 0.01)]
    if not matched:
        return [] if min_score > 0.0 else scored[:top_k]
    # Prune low-signal distractors when the top tool has strong confidence
    top_score = matched[0][1]
    if top_score >= 14.0:
        cutoff = max(6.0, top_score * 0.5)
        pruned = [item for item in matched if item[1] >= cutoff]
        if pruned:
            matched = pruned
    elif top_score >= 8.0:
        cutoff = max(3.0, top_score * 0.35)
        pruned = [item for item in matched if item[1] >= cutoff]
        if pruned:
            matched = pruned
    return matched[:top_k]
