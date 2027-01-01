#!/usr/bin/env python3
"""HANDOFF NOTE: generate a short AI/human handoff summary from git status, diff, and orchestrator state.

    python3 tools/handoff_note.py [--root .] [--out HANDOFF.md]
    python3 tools/handoff_note.py --root . --from gemini --to claude --next "Run gate" --compact

CONTACTS: nothing. Reads local git state, .toolkit/last-gate.json, and orchestrator.json only. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def git(root: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(root), *args], check=False, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout.strip() if r.returncode == 0 else ""


def gate_summary(root: Path) -> str:
    marker = root / ".toolkit" / "last-gate.json"
    if not marker.is_file():
        return "not run"
    try:
        info = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "unreadable"
    state = "PASS" if info.get("passed") else "FAIL"
    scope = "full" if info.get("full") else "fast"
    dirty = " (dirty)" if info.get("dirty") else ""
    return f"{state} [{scope}]{dirty}"


def _load_orch(root: Path) -> dict | None:
    for p in (root / "_shared" / "orchestrator.json", Path.home() / ".config" / "project-toolkit" / "orchestrator.json"):
        if p.is_file():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
    return None


def build_compact(
    root: Path,
    sender: str,
    recipient: str,
    next_step: str,
    issue: str,
    goal: str = "",
    orch_state: dict | None = None,
) -> str:
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD") or "(not a git repo)"
    head = git(root, "rev-parse", "--short", "HEAD") or "-"
    raw_status = git(root, "status", "--short")
    lines = [ln for ln in raw_status.splitlines() if ln.strip()]
    shown = lines[:10]
    extra = f"\n... (+{len(lines) - 10} more)" if len(lines) > 10 else ""
    changed = "\n".join(shown) + extra if shown else "(clean)"
    stat = git(root, "diff", "--stat") or "(no unstaged diff)"
    stat_lines = stat.splitlines()
    if len(stat_lines) > 6:
        stat = "\n".join(stat_lines[:5] + [stat_lines[-1]])
    has_graph = "yes" if (root / "graphify-out" / "graph.json").is_file() else "no"
    orch = orch_state or _load_orch(root) or {}

    header = [
        "# Orchestrator Handoff Packet",
        f"- **Chair:** `{sender or orch.get('previous_chair', 'ai')}` -> `{recipient or orch.get('active_chair', 'next-ai')}`",
        f"- **Branch:** `{branch}` (`{head}`) | **Gate:** {gate_summary(root)} | **Graphify:** {has_graph}",
    ]
    if goal or orch.get("goal"):
        header.append(f"- **Goal:** {goal or orch['goal']}")
    if issue:
        header.append(f"- **Issue:** #{issue}")
    lanes = orch.get("lanes") or {}
    if lanes:
        lane_str = ", ".join(f"{k}:{v.get('ai','?')}[{v.get('status','?')}]" for k, v in list(lanes.items())[:5])
        header.append(f"- **Lanes:** {lane_str}")
    usage = orch.get("usage_snapshot") or {}
    if usage:
        u_str = ", ".join(f"{k}:{v.get('status','?')}" for k, v in usage.items() if k in ("agy", "codex", "claude", "gemini"))
        header.append(f"- **Usage:** {u_str}")
    if next_step:
        header.append(f"- **Next:** {next_step}")
    return "\n".join(header) + f"\n\n## Changed ({len(lines)})\n```\n{changed}\n```\n\n## Diff\n```\n{stat}\n```\n"


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--out", type=Path)
    ap.add_argument("--from", dest="sender", default="", help="Source AI (e.g. gemini)")
    ap.add_argument("--to", dest="recipient", default="", help="Target AI (e.g. claude)")
    ap.add_argument("--goal", default="", help="Current objective")
    ap.add_argument("--next", dest="next_step", default="", help="Exact next step for target AI")
    ap.add_argument("--issue", default="", help="Linked GitHub/called-it issue number")
    ap.add_argument("--compact", action="store_true", help="Emit <350-token structured handoff")
    args = ap.parse_args(argv)

    if args.compact or args.sender or args.recipient or args.next_step or args.issue or args.goal:
        note = build_compact(args.root, args.sender, args.recipient, args.next_step, args.issue, goal=args.goal)
    else:
        branch = git(args.root, "rev-parse", "--abbrev-ref", "HEAD") or "(not a git repo)"
        status = git(args.root, "status", "--short") or "(clean)"
        stat = git(args.root, "diff", "--stat") or "(no unstaged diff)"
        note = f"# Handoff Note\n\n- **Branch:** `{branch}`\n\n## Changed Files\n```\n{status}\n```\n\n## Diff Summary\n```\n{stat}\n```\n"

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(note)
        print(f"Status: pass: wrote {args.out}")
    else:
        print(note)
        print("Status: pass: handoff generated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
