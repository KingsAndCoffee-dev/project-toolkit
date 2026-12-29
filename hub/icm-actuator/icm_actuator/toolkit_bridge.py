from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List

MUTATING_OR_EXTERNAL_FILES = {
    "safe_push.py",
    "enable_hooks.py",
    "init.py",
    "todo_batch.py",
    "folder_map_sync.py",
    "house_rules.py",
    "settings.py",
    "changelog_gen.py",
    "handoff_note.py",
    "gaps.py",
    "activity.py",
    "mcp_server.py",
    "toolkit_ui.py",
    "gemini_cli.py",
    "called_it.py",
    "round_table.py",
    "rules_court.py",
    "merge_check.py",
    "design_spec.py",
}

CATEGORY_DOMAIN = {
    "Quality gates": "royal_roast",
    "Agents & rules": "royal_roast",
    "Project structure": "files",
    "Security & secrets": "security",
    "Testing": "testing",
    "Web & design": "web_macos",
}


def _known_spec(filename: str, tool_path: str) -> Dict[str, Any] | None:
    """Exact verified CLI templates for Royal Roast tools that require subcommands or special args."""
    specs: Dict[str, Dict[str, Any]] = {
        "answer_cache.py": {
            "cmd": ["python3", tool_path, "--root", "{target_dir}", "stats"],
            "args": {"target_dir": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
        "researcher.py": {
            "cmd": ["python3", tool_path, "--root", "{target_dir}", "status"],
            "args": {"target_dir": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
        "review_trigger.py": {
            "cmd": ["python3", tool_path, "stats"],
            "args": {"target_dir": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
        "registry.py": {
            "cmd": ["python3", tool_path, "doctor"],
            "args": {"target_dir": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
        "toolkit.py": {
            "cmd": ["python3", tool_path, "--folder", "{target_dir}", "health"],
            "args": {"target_dir": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
        "house_blend.py": {
            "cmd": ["python3", tool_path, "--root", "{target_dir}"],
            "args": {"target_dir": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
        "gate.py": {
            "cmd": ["python3", tool_path, "--fast"],
            "args": {"cwd": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
        "material_map.py": {
            "cmd": ["python3", tool_path, "--list"],
            "args": {"target_dir": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
        "ui_check.py": {
            "cmd": ["python3", tool_path, "--list", "{target_dir}"],
            "args": {"target_dir": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
        "design_library.py": {
            "cmd": ["python3", tool_path, "list"],
            "args": {"target_dir": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
        "library.py": {
            "cmd": ["python3", tool_path, "list"],
            "args": {"target_dir": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
        "commit_msg_check.py": {
            "cmd": ["python3", tool_path, "{message}"],
            "args": {"message": {"type": "string", "description": "Commit message to validate.", "required": True}},
        },
        "flaky_watch.py": {
            "cmd": ["python3", tool_path, "--runs", "2", "python3", "--version"],
            "args": {"target_dir": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
        "smoke_check.py": {
            "cmd": ["python3", tool_path, "python3", "--version"],
            "args": {"target_dir": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
        "a11y_check.py": {
            "cmd": ["python3", tool_path, "{html_file}"],
            "args": {"html_file": {"type": "string", "description": "HTML file to audit.", "required": True}},
        },
        "first_pour.py": {
            "cmd": ["python3", tool_path],
            "args": {"target_dir": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
        "stats.py": {
            "cmd": ["python3", tool_path],
            "args": {"target_dir": {"type": "string", "description": "Project directory.", "default": ".", "required": True}},
        },
    }
    return specs.get(filename)


def _detect_root_flag(tool_path: Path) -> bool:
    if not tool_path.exists() or tool_path.suffix != ".py":
        return False
    try:
        head = tool_path.read_text(encoding="utf-8", errors="ignore")[:4000]
        return '"--root"' in head or "'--root'" in head
    except OSError:
        return False


def _make_cartridge_name(filename: str) -> str:
    stem = Path(filename).stem.lower()
    stem = re.sub(r"[^a-z0-9_]+", "_", stem).strip("_")
    return f"tk_{stem}"[:40]


def import_toolkit_registry(registry_path: Path, out_dir: Path) -> Dict[str, int]:
    """Auto-generate ICM Tool Cartridges from a Royal Roast project-toolkit registry.json."""
    data = json.loads(registry_path.read_text(encoding="utf-8"))
    tools_dir = registry_path.parent
    tools = data.get("tools", {})
    out_dir.mkdir(parents=True, exist_ok=True)

    imported = 0
    safe_count = 0
    confirm_count = 0

    for tid, info in sorted(tools.items()):
        if info.get("status", "active") != "active":
            continue
        filename = str(info["file"])
        tool_path = tools_dir / filename
        cname = _make_cartridge_name(filename)
        title = str(info.get("title", filename))
        describer = str(info.get("describer", title))
        category = str(info.get("category", "Quality gates"))
        risk = "confirm" if filename in MUTATING_OR_EXTERNAL_FILES else "safe"
        safe_count += 1 if risk == "safe" else 0
        confirm_count += 1 if risk == "confirm" else 0

        stem_tokens = [t for t in re.findall(r"[a-z0-9]+", Path(filename).stem.lower()) if len(t) >= 2]
        title_tokens = [t for t in re.findall(r"[a-z0-9]+", title.lower()) if len(t) >= 3]
        desc_tokens = [
            t
            for t in re.findall(r"[a-z0-9]+", describer.lower())
            if len(t) >= 3 and t not in ("run", "check", "for", "the", "and", "files", "file", "new", "tool", "local")
        ]
        keywords = sorted(set([tid.lower(), Path(filename).stem.lower()] + stem_tokens + title_tokens + desc_tokens))

        known = _known_spec(filename, str(tool_path))
        if known:
            cmd_template = known["cmd"]
            cart_args = known["args"]
        elif filename.endswith(".py"):
            cmd_template = ["python3", str(tool_path), "--root", "{target_dir}"] if _detect_root_flag(tool_path) else ["python3", str(tool_path), "{target_dir}"]
            cart_args = {"target_dir": {"type": "string", "description": "Target project directory.", "default": ".", "required": True}}
        else:
            cmd_template = ["node", str(tool_path), "{target_dir}"]
            cart_args = {"target_dir": {"type": "string", "description": "Target project directory.", "default": ".", "required": True}}

        summary = f"Toolkit {tid} ({title}): {describer}."[:118]
        cart = {
            "name": cname,
            "summary": summary,
            "executor": "template_cmd",
            "risk": risk,
            "domain": CATEGORY_DOMAIN.get(category, "royal_roast"),
            "keywords": keywords,
            "command_template": cmd_template,
            "args": cart_args,
        }
        (out_dir / f"{cname}.json").write_text(json.dumps(cart, indent=2) + "\n", encoding="utf-8")
        imported += 1

    return {"imported": imported, "safe": safe_count, "confirm": confirm_count}
