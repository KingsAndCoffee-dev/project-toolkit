#!/usr/bin/env python3
"""MAP ROOM: refresh or create a graphify code map for every project in a folder.

    python3 tools/graphify_all.py [--root ~/Developer]     run now and print results
    python3 tools/graphify_all.py --hook                   run in the background, at most once an hour

CONTACTS: nothing. It runs your local `graphify` CLI (no LLM; AI keys are removed from its environment).
A project is a folder with .git, AGENTS.md or an existing map. Skips git worktree copies, backups,
screenshot folders and venvs, and keeps graphify-out/ out of git via .git/info/exclude. Stdlib only.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import sysconfig
import time
from pathlib import Path

SKIP = ("backup", "shots", "venv", "-diag", "-reviews", "-work")
KEYS = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY")
CACHE = Path.home() / ".cache"


def projects(root: Path) -> list[Path]:
    found = []
    for p in sorted(x for x in root.iterdir() if x.is_dir()):
        if any(s in p.name for s in SKIP) or (p / ".git").is_file():  # .git file = worktree copy
            continue
        if (p / ".git").exists() or (p / "AGENTS.md").exists() or (p / "graphify-out" / "graph.json").exists() or (
                root == Path(__file__).resolve().parents[2] and (p / "README.md").exists()):  # synced copies have no .git
            found.append(p)
    return found


def exclude_map(p: Path) -> None:
    if not (p / ".git").is_dir():
        return
    ignored = subprocess.run(["git", "-C", str(p), "check-ignore", "-q", "graphify-out/graph.json"]).returncode == 0
    if not ignored:
        with open(p / ".git" / "info" / "exclude", "a", encoding="utf-8") as f:
            f.write("graphify-out/\n")


def default_root() -> Path:
    """~/Developer when it exists, else the folder holding the toolkit (the same layout on both PCs)."""
    dev = Path.home() / "Developer"
    return dev if dev.is_dir() else Path(__file__).resolve().parents[2]


def run(root: Path) -> int:
    graphify = shutil.which("graphify") or shutil.which("graphify", path=os.pathsep.join(
        [str(Path.home() / ".local" / "bin"), sysconfig.get_path("scripts"), sysconfig.get_path("scripts", f"{os.name}_user")]))
    if not graphify:
        print("Status: fail: graphify is not installed (python -m pip install graphifyy)")
        return 1
    lock = CACHE / "graphify-all.lock"
    CACHE.mkdir(parents=True, exist_ok=True)
    if lock.exists() and time.time() - lock.stat().st_mtime > 3600:
        lock.rmdir()  # stale lock from a crashed run
    try:
        lock.mkdir()
    except FileExistsError:
        print("already running")
        return 0
    env = {k: v for k, v in os.environ.items() if k not in KEYS}
    failed = 0
    try:
        for p in projects(root):
            ok = subprocess.run([graphify, "update", str(p)], env=env, capture_output=True).returncode == 0
            print(f"{'ok  ' if ok else 'FAIL'} {p.name}", flush=True)
            failed += not ok
            exclude_map(p)
    finally:
        lock.rmdir()
    print(f"Status: {'fail' if failed else 'pass'}: {failed} failed")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=default_root())
    ap.add_argument("--hook", action="store_true", help="background run, at most once an hour, silent")
    args = ap.parse_args(argv)
    if not args.root.is_dir():
        print(f"Status: fail: no folder {args.root}")
        return 1
    if args.hook:
        log = CACHE / "graphify-all.log"
        if log.exists() and time.time() - log.stat().st_mtime < 3600:
            return 0
        CACHE.mkdir(parents=True, exist_ok=True)
        with open(log, "w", encoding="utf-8") as out:
            subprocess.Popen([sys.executable, __file__, "--root", str(args.root)], stdout=out, stderr=out,
                             stdin=subprocess.DEVNULL, start_new_session=True)
        return 0
    return run(args.root.resolve())


if __name__ == "__main__":
    raise SystemExit(main())
