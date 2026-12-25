#!/usr/bin/env python3
"""Non-destructive workflow rollout for Stephen's active ~/Developer repos.

Never overwrites existing files. Never touches dirty tracked files.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

DEV = Path.home() / "Developer"
TEMPLATES = Path(__file__).resolve().parent

STATIC_SITES = {"cremaclip-site", "kingsandcoffee-site", "starside-website"}
REPOS = {
    "project-toolkit": {"github": True, "skip_ci": True},
    "crema-clip": {"github": True, "skip_ci": True},
    "Local AI project": {"github": True, "skip_ci": True},
    "just-move-it": {"github": True, "skip_ci": False},
    "cremaclip-site": {"github": True, "skip_ci": False},
    "kingsandcoffee-site": {"github": True, "skip_ci": False},
    "starside-website": {"github": True, "skip_ci": False},
    "agent-monitor": {"github": True, "skip_ci": True},
    "pogdex": {"github": True, "skip_ci": True},
    "design": {"github": True, "skip_ci": False},
    "starside-app": {"github": True, "skip_ci": False},
    "starside-ops": {"github": True, "skip_ci": False},
    "ded-crowny-3d": {"github": False, "skip_ci": True},
    "kingsandcoffee-scan-tool": {"github": False, "skip_ci": True},
    "pixelmator-toolkit": {"github": False, "skip_ci": True},
}


def make_gate_json(repo_name: str) -> str:
    steps = [
        {"name": "tree", "fast": True, "run": ["python3", "../project-toolkit/tools/tree_check.py"]},
        {"name": "secrets", "fast": True, "run": ["node", "../project-toolkit/tools/secret_scan.mjs", "."]},
    ]
    if repo_name in STATIC_SITES:
        steps.append({"name": "ui", "fast": True, "run": ["python3", "../project-toolkit/tools/ui_check.py", "."]})
        steps.append({"name": "a11y", "fast": True, "run": ["python3", "../project-toolkit/tools/a11y_check.py", "."]})
    return json.dumps({"steps": steps}, indent=2) + "\n"


def copy_if_missing(src: Path, dst: Path, apply: bool) -> bool:
    if dst.exists():
        return False
    if apply:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    return True


def write_if_missing(content: str, dst: Path, apply: bool) -> bool:
    if dst.exists():
        return False
    if apply:
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(content, encoding="utf-8", newline="\n")
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="Write missing files")
    args = ap.parse_args()

    created: list[str] = []
    for name, cfg in REPOS.items():
        repo = DEV / name
        if not (repo / ".git").exists():
            continue
        if write_if_missing(make_gate_json(name), repo / "gate.json", args.apply):
            created.append(f"{name}/gate.json")
        if copy_if_missing(TEMPLATES / "ROUND-TABLE.md", repo / "ROUND-TABLE.md", args.apply):
            created.append(f"{name}/ROUND-TABLE.md")
        if copy_if_missing(TEMPLATES / "PULL_REQUEST_TEMPLATE.md", repo / ".github" / "PULL_REQUEST_TEMPLATE.md", args.apply):
            created.append(f"{name}/.github/PULL_REQUEST_TEMPLATE.md")
        if cfg["github"] and not cfg["skip_ci"]:
            if copy_if_missing(TEMPLATES / "toolkit-gate.yml", repo / ".github" / "workflows" / "toolkit-gate.yml", args.apply):
                created.append(f"{name}/.github/workflows/toolkit-gate.yml")

    mode = "APPLIED" if args.apply else "DRY-RUN"
    print(f"=== WORKFLOW ROLLOUT ({mode}) ===")
    for item in created:
        print(f"+ {item}")
    print(f"Total: {len(created)} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
