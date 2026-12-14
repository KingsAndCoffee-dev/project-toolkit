#!/usr/bin/env python3
"""Auto-sync the ICM projects table in ~/FOLDER-MAP.md.

Scans ~/Developer for ICM repos (containing AGENTS.md or icm/INDEX.md),
checks git status and stage check.md pass counts, and updates only the
block between <!-- ICM-AUTO:START --> and <!-- ICM-AUTO:END -->.
"""

import argparse
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HOME = Path.home()
DEV_DIR = HOME / "Developer"
DEFAULT_MAP = HOME / "FOLDER-MAP.md"
START_MARKER = "<!-- ICM-AUTO:START -->"
END_MARKER = "<!-- ICM-AUTO:END -->"

SKIP_DIRS = {
    ".git", "node_modules", "target", "dist", "build", ".next",
    ".venv", "venv", "__pycache__", ".cache", "coverage",
}
SKIP_REPOS = {"Local AI project"}


def is_git_worktree(repo_dir: Path) -> bool:
    git_path = repo_dir / ".git"
    return git_path.is_file()


def git_status(repo_dir: Path) -> str:
    if not (repo_dir / ".git").exists():
        return "not-git"
    try:
        res = subprocess.run(
            ["git", "-C", str(repo_dir), "status", "--porcelain"],
            capture_output=True, text=True, timeout=5,
        )
        lines = [l for l in res.stdout.splitlines() if l.strip()]
        return f"dirty ({len(lines)})" if lines else "clean"
    except Exception:
        return "git-error"


def scan_icm_stages(repo_dir: Path) -> str:
    passed = 0
    other = 0
    for root, dirs, files in os.walk(repo_dir):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        if "check.md" in files and Path(root).name == "output":
            fp = Path(root) / "check.md"
            try:
                first_line = fp.read_text(encoding="utf-8", errors="ignore").splitlines()[0].strip()
            except Exception:
                first_line = ""
            if first_line.lower().startswith("status: pass"):
                passed += 1
            else:
                other += 1
    if passed == 0 and other == 0:
        return "—"
    if other == 0:
        return f"{passed} pass"
    return f"{passed} pass / {other} open"


def find_icm_repos(dev_dir: Path):
    rows = []
    if not dev_dir.exists():
        return rows
    for entry in sorted(dev_dir.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        if entry.name in SKIP_REPOS or is_git_worktree(entry):
            continue
        has_index = (entry / "icm" / "INDEX.md").is_file()
        has_agents = (entry / "AGENTS.md").is_file()
        if not (has_index or has_agents):
            continue
        start_here = "`icm/INDEX.md`" if has_index else "`AGENTS.md`"
        if has_index and (entry / "icm" / "_tools" / "status_all.py").is_file():
            start_here = "`icm/INDEX.md`, then `python3 icm/_tools/status_all.py`"
        rows.append({
            "repo": f"`~/Developer/{entry.name}`",
            "start": start_here,
            "git": git_status(entry),
            "stages": scan_icm_stages(entry),
        })
    return rows


def render_table(rows) -> str:
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        START_MARKER,
        f"_Auto-synced {stamp} via `project-toolkit/tools/folder_map_sync.py`._",
        "",
        "| Repo | Start here | Git | ICM stages |",
        "| --- | --- | --- | --- |",
    ]
    for r in rows:
        lines.append(f"| {r['repo']} | {r['start']} | {r['git']} | {r['stages']} |")
    lines.append(END_MARKER)
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync ICM projects table in ~/FOLDER-MAP.md")
    parser.add_argument("--map", type=Path, default=DEFAULT_MAP, help="Path to FOLDER-MAP.md")
    parser.add_argument("--dev", type=Path, default=DEV_DIR, help="Path to Developer directory")
    parser.add_argument("--write", action="store_true", help="Write changes to FOLDER-MAP.md")
    args = parser.parse_args()

    if not args.map.is_file():
        print(f"Error: {args.map} not found", file=sys.stderr)
        return 1

    content = args.map.read_text(encoding="utf-8")
    if START_MARKER not in content or END_MARKER not in content:
        print(f"Error: markers {START_MARKER} / {END_MARKER} not found in {args.map}", file=sys.stderr)
        return 1

    rows = find_icm_repos(args.dev)
    block = render_table(rows)
    pattern = re.compile(re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER), re.DOTALL)
    updated = pattern.sub(block, content, count=1)

    if args.write:
        args.map.write_text(updated, encoding="utf-8")
        print(f"Updated {args.map} ({len(rows)} ICM repos).")
    else:
        print(block)
        print(f"\n[dry-run] Found {len(rows)} ICM repos. Pass --write to update {args.map}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
