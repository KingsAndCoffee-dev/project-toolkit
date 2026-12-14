#!/usr/bin/env python3
"""Auto-sync an ICM projects table in a Markdown folder map.

Scans a workspace directory for ICM repos (containing AGENTS.md or icm/INDEX.md),
checks git status and stage check.md pass counts, and updates only the
block between <!-- ICM-AUTO:START --> and <!-- ICM-AUTO:END -->.

    python3 path/to/folder_map_sync.py --map FOLDER-MAP.md --root ~/Developer [--skip NAME ...] [--write]

Stdlib only; works on Windows, macOS and Linux.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HOME = Path.home()
DEFAULT_ROOT = HOME / "Developer"
DEFAULT_MAP = HOME / "FOLDER-MAP.md"
START_MARKER = "<!-- ICM-AUTO:START -->"
END_MARKER = "<!-- ICM-AUTO:END -->"

SKIP_DIRS = {
    ".git", "node_modules", "target", "dist", "build", ".next",
    ".venv", "venv", "__pycache__", ".cache", "coverage",
}


def is_git_worktree(repo_dir: Path) -> bool:
    return (repo_dir / ".git").is_file()


def git_status(repo_dir: Path) -> str:
    if not (repo_dir / ".git").exists():
        return "not-git"
    try:
        res = subprocess.run(
            ["git", "-C", str(repo_dir), "status", "--porcelain"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5,
        )
        lines = [line for line in res.stdout.splitlines() if line.strip()]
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
                lines = fp.read_text(encoding="utf-8", errors="ignore").splitlines()
                first_line = lines[0].strip() if lines else ""
            except Exception:
                first_line = ""
            if first_line.lower().startswith("status: pass"):
                passed += 1
            else:
                other += 1
    if passed == 0 and other == 0:
        return "-"
    if other == 0:
        return f"{passed} pass"
    return f"{passed} pass / {other} open"


def display_repo(entry: Path) -> str:
    try:
        rel = entry.resolve().relative_to(HOME.resolve())
        return f"`~/{rel.as_posix()}`"
    except ValueError:
        return f"`{entry.as_posix()}`"


def find_icm_repos(root_dir: Path, skip_repos: set[str]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    if not root_dir.exists():
        return rows
    for entry in sorted(root_dir.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        if entry.name in skip_repos or is_git_worktree(entry):
            continue
        has_index = (entry / "icm" / "INDEX.md").is_file()
        has_agents = (entry / "AGENTS.md").is_file()
        if not (has_index or has_agents):
            continue
        start_here = "`icm/INDEX.md`" if has_index else "`AGENTS.md`"
        if has_index and (entry / "icm" / "_tools" / "status_all.py").is_file():
            start_here = "`icm/INDEX.md`, then `python3 icm/_tools/status_all.py`"
        rows.append({
            "repo": display_repo(entry),
            "start": start_here,
            "git": git_status(entry),
            "stages": scan_icm_stages(entry),
        })
    return rows


def render_table(rows: list[dict[str, str]]) -> str:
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


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Sync an ICM projects table in a Markdown folder map")
    parser.add_argument("--map", type=Path, default=DEFAULT_MAP, help="Path to FOLDER-MAP.md")
    parser.add_argument("--root", "--dev", dest="root", type=Path, default=DEFAULT_ROOT,
                        help="Directory containing project repos (default: ~/Developer)")
    parser.add_argument("--skip", action="append", default=[],
                        help="Repo folder name to skip (repeatable)")
    parser.add_argument("--write", action="store_true", help="Write changes to the map file")
    args = parser.parse_args(argv)

    if not args.map.is_file():
        print(f"Error: {args.map} not found", file=sys.stderr)
        return 1

    content = args.map.read_text(encoding="utf-8")
    if START_MARKER not in content or END_MARKER not in content:
        print(f"Error: markers {START_MARKER} / {END_MARKER} not found in {args.map}", file=sys.stderr)
        return 1

    rows = find_icm_repos(args.root, set(args.skip))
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
