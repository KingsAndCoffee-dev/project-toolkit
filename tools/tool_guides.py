#!/usr/bin/env python3
"""TOOL GUIDES: generate, view, and verify Markdown ICM-actuator guides for all toolkit tools.

    python3 tools/tool_guides.py generate
    python3 tools/tool_guides.py show T01
    python3 tools/tool_guides.py check
    python3 tools/tool_guides.py sync-actuator [--actuator-dir PATH]

Stdlib only. Works standalone (multi-AI and icm-actuator are optional).
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GUIDES_DIR = ROOT / "docs" / "tools"
sys.path.insert(0, str(HERE))
import registry  # noqa: E402

MUTATING_OR_EXTERNAL = {
    "safe_push.py", "enable_hooks.py", "init.py", "todo_batch.py",
    "folder_map_sync.py", "house_rules.py", "settings.py", "changelog_gen.py",
    "handoff_note.py", "gaps.py", "activity.py", "mcp_server.py",
    "toolkit_ui.py", "gemini_cli.py", "called_it.py", "round_table.py",
    "rules_court.py", "merge_check.py", "design_spec.py",
}
CATEGORY_DOMAIN = {
    "Quality gates": "royal_roast", "Agents & rules": "royal_roast",
    "Project structure": "files", "Security & secrets": "security",
    "Testing": "testing", "Web & design": "web_macos",
}


def cartridge_name(filename: str) -> str:
    stem = re.sub(r"[^a-z0-9_]+", "_", Path(filename).stem.lower()).strip("_")
    return f"tk_{stem}"[:40]


def guide_rel_path(filename: str) -> str:
    return f"docs/tools/{Path(filename).stem}.md"


def _extract_doc(path: Path) -> tuple[str, list[str]]:
    if not path.is_file():
        return "", []
    text = path.read_text(encoding="utf-8", errors="replace")
    doc = ""
    if path.suffix == ".py":
        try:
            doc = ast.get_docstring(ast.parse(text)) or ""
        except SyntaxError:
            doc = ""
    if not doc:
        lines = []
        for ln in text.splitlines()[:20]:
            s = ln.strip()
            if s.startswith(("//", "#!")) or s in ("/**", "*/", "/*", '"""'):
                s = s.lstrip("/*# ").strip()
            elif s.startswith("*"):
                s = s.lstrip("* ").strip()
            else:
                continue
            if s and not s.startswith("!"):
                lines.append(s)
        doc = "\n".join(lines)
    doc_lines = [ln.rstrip() for ln in doc.splitlines() if ln.strip()]
    summary = doc_lines[0] if doc_lines else ""
    usage = [ln.strip() for ln in doc_lines[1:] if any(k in ln for k in ("python", "node ", " --", "check", "status"))][:3]
    return summary, usage


def _direct_cmd(filename: str, tool_path: Path) -> str:
    runner = "node" if filename.endswith((".cjs", ".mjs", ".js")) else "python3"
    special = {
        "ai_router.py": f"{runner} tools/{filename} --task \"<task>\"",
        "tool_guides.py": f"{runner} tools/{filename} check",
        "registry.py": f"{runner} tools/{filename} doctor",
        "nano_actuator.py": f"{runner} tools/{filename} status",
        "gate.py": f"{runner} tools/{filename} --fast",
        "library.py": f"{runner} tools/{filename} list",
        "design_library.py": f"{runner} tools/{filename} list",
    }
    if filename in special:
        return special[filename]
    head = tool_path.read_text(encoding="utf-8", errors="ignore")[:3000] if tool_path.is_file() else ""
    if runner == "python3" and ('"--root"' in head or "'--root'" in head):
        return f"{runner} tools/{filename} --root ."
    return f"{runner} tools/{filename}"


def render_guide(tid: str, info: dict) -> str:
    fname = info["file"]
    stem = Path(fname).stem
    title = info.get("title", stem)
    cat = info.get("category", "General")
    desc = info.get("describer", title)
    risk = "confirm" if fname in MUTATING_OR_EXTERNAL else "safe"
    cart = cartridge_name(fname)
    tool_path = HERE / fname
    summary, usage = _extract_doc(tool_path)
    direct = _direct_cmd(fname, tool_path)
    run_hint = f"run {tid} {stem.replace('_', ' ')}"
    approve_note = " (requires explicit `--approve`)" if risk == "confirm" else ""

    lines = [
        f"# {tid} — {title} (`{fname}`)",
        "",
        f"> **{cat}** · {desc} · Risk: `{risk}` · Cartridge: `{cart}`",
        "",
    ]
    if summary:
        lines += [summary, ""]
    if usage:
        lines += ["**CLI examples:**", "```bash", *usage, "```", ""]
    lines += [
        "## ICM Actuator (Optional — 0 Cloud Tokens)",
        "",
        f"- **Preview route:** `icm-actuator route \"{tid} {stem} {desc}\"`",
        f"- **Run once:** `icm-actuator run \"{run_hint}\"`{approve_note}",
        f"- **Batch:** `icm-actuator batch \"{run_hint}\"`",
        f"- **MCP (`toolkit_actuator`):** `{{\"action\": \"run\", \"task\": \"{run_hint}\", \"brief\": true}}`",
        "",
        "Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.",
        "",
        "## Direct Run (Single-AI / No-Actuator Fallback)",
        "",
        "```bash",
        direct,
        "```",
        "",
    ]
    return "\n".join(lines)


def cmd_generate() -> int:
    reg = registry.load_reg()
    GUIDES_DIR.mkdir(parents=True, exist_ok=True)
    count = 0
    for tid, info in sorted(reg["tools"].items()):
        if info.get("status", "active") != "active":
            continue
        rel = guide_rel_path(info["file"])
        (ROOT / rel).write_text(render_guide(tid, info), encoding="utf-8")
        info["guide"] = rel
        info["actuator"] = {
            "cartridge": cartridge_name(info["file"]),
            "risk": "confirm" if info["file"] in MUTATING_OR_EXTERNAL else "safe",
        }
        count += 1
    registry.save_reg(reg)
    print(f"Generated {count} tool guide(s) in docs/tools/")
    return 0


def find_tool(reg: dict, query: str) -> tuple[str, dict] | None:
    q = query.strip().lower()
    for tid, info in reg["tools"].items():
        fname = info["file"].lower()
        stem = Path(fname).stem
        if q in (tid.lower(), fname, stem):
            return tid, info
    return None


def cmd_show(query: str) -> int:
    reg = registry.load_reg()
    hit = find_tool(reg, query)
    if not hit:
        print(f"FAIL unknown tool: {query}")
        return 1
    _, info = hit
    p = ROOT / guide_rel_path(info["file"])
    if not p.is_file():
        print(f"FAIL missing guide: {p} (run: python3 tools/tool_guides.py generate)")
        return 1
    print(p.read_text(encoding="utf-8").rstrip())
    return 0


def cmd_check() -> int:
    reg = registry.load_reg()
    bad = 0
    total = 0
    for tid, info in sorted(reg["tools"].items()):
        if info.get("status", "active") != "active":
            continue
        total += 1
        p = ROOT / guide_rel_path(info["file"])
        if not p.is_file():
            print(f"FAIL {tid} ({info['file']}): missing {p.relative_to(ROOT)}")
            bad += 1
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        if "## ICM Actuator" not in txt or "## Direct Run" not in txt:
            print(f"FAIL {tid} ({info['file']}): guide missing required sections")
            bad += 1
    print(f"Status: {'pass' if not bad else 'fail'}: {total - bad}/{total} tool guides verified")
    return 1 if bad else 0


def _portable_cmd(old_cmd: list[str], filename: str) -> list[str]:
    target = f"~/Developer/project-toolkit/tools/{filename}"
    return [target if isinstance(p, str) and p.endswith(f"/tools/{filename}") else p for p in old_cmd]


def cmd_sync_actuator(actuator_dir: str | None) -> int:
    cand = Path(actuator_dir).expanduser() if actuator_dir else Path(
        os.environ.get("ICM_ACTUATOR_DIR", str(Path.home() / ".gemini" / "antigravity" / "scratch" / "icm-actuator"))
    )
    out_dir = cand / "cartridges" / "toolkit"
    if not cand.is_dir() or not (cand / "icm_actuator").is_dir():
        print("SKIP: icm-actuator not found (optional)")
        return 0
    out_dir.mkdir(parents=True, exist_ok=True)
    reg = registry.load_reg()
    synced = 0
    for tid, info in sorted(reg["tools"].items()):
        if info.get("status", "active") != "active":
            continue
        fname = info["file"]
        cname = cartridge_name(fname)
        cpath = out_dir / f"{cname}.json"
        existing = json.loads(cpath.read_text(encoding="utf-8")) if cpath.is_file() else {}
        tool_ref = f"~/Developer/project-toolkit/tools/{fname}"
        if existing.get("command_template") and existing.get("args"):
            cmd_template = _portable_cmd(existing["command_template"], fname)
            cart_args = existing["args"]
        elif fname == "ai_router.py":
            cmd_template = ["python3", tool_ref, "--task", "{task}"]
            cart_args = {"task": {"type": "string", "description": "Task description to route.", "required": True}}
        elif fname == "tool_guides.py":
            cmd_template = ["python3", tool_ref, "check"]
            cart_args = {"target_dir": {"type": "string", "description": "Target project directory.", "default": ".", "required": True}}
        elif fname == "nano_actuator.py":
            cmd_template = ["python3", tool_ref, "status"]
            cart_args = {"target_dir": {"type": "string", "description": "Target project directory.", "default": ".", "required": True}}
        elif fname.endswith(".py"):
            head = (HERE / fname).read_text(encoding="utf-8", errors="ignore")[:3000] if (HERE / fname).is_file() else ""
            cmd_template = ["python3", tool_ref, "--root", "{target_dir}"] if ('"--root"' in head or "'--root'" in head) else ["python3", tool_ref, "{target_dir}"]
            cart_args = {"target_dir": {"type": "string", "description": "Target project directory.", "default": ".", "required": True}}
        else:
            cmd_template = ["node", tool_ref, "{target_dir}"]
            cart_args = {"target_dir": {"type": "string", "description": "Target project directory.", "default": ".", "required": True}}

        stem_tok = [t for t in re.findall(r"[a-z0-9]+", Path(fname).stem.lower()) if len(t) >= 2]
        title_tok = [t for t in re.findall(r"[a-z0-9]+", info.get("title", "").lower()) if len(t) >= 3]
        keywords = sorted(set(existing.get("keywords", []) + [tid.lower(), Path(fname).stem.lower()] + stem_tok + title_tok))
        cart = {
            "name": cname,
            "summary": f"Toolkit {tid} ({info.get('title', fname)}): {info.get('describer', fname)}."[:118],
            "executor": "template_cmd",
            "risk": "confirm" if fname in MUTATING_OR_EXTERNAL else "safe",
            "domain": CATEGORY_DOMAIN.get(info.get("category", ""), "royal_roast"),
            "keywords": keywords,
            "command_template": cmd_template,
            "args": cart_args,
        }
        cpath.write_text(json.dumps(cart, indent=2) + "\n", encoding="utf-8")
        synced += 1
    print(f"Synced {synced} cartridge(s) to {out_dir}")
    return 0


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("generate", help="Generate Markdown guides for all active tools")
    p_show = sub.add_parser("show", help="Print a tool's Markdown guide")
    p_show.add_argument("tool", help="Tool ID (e.g. T01) or filename/stem")
    sub.add_parser("check", help="Verify every active tool has a valid guide")
    p_sync = sub.add_parser("sync-actuator", help="Sync cartridges to optional icm-actuator")
    p_sync.add_argument("--actuator-dir", default=None)
    args = ap.parse_args(argv)
    if args.cmd == "generate":
        return cmd_generate()
    if args.cmd == "show":
        return cmd_show(args.tool)
    if args.cmd == "check":
        return cmd_check()
    if args.cmd == "sync-actuator":
        return cmd_sync_actuator(args.actuator_dir)
    ap.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
