#!/usr/bin/env python3
"""TODO BATCH: run a JSON batch of local tasks idempotently and prune finished lines from a TODO file.

    python3 path/to/todo_batch.py tasks.json [--todo TODO.md] [--stop-fast] [--dry-run] [--force]

Each task in tasks.json is:
  {"name": "lint", "run": ["python3", "tools/tree_check.py"], "cwd": ".", "timeout": 120, "todo_match": "text in TODO.md"}

A matching line in --todo is removed ONLY after its task succeeds (exit code 0).
A task that already succeeded has a done record in --done-dir and is skipped on rerun; --force runs it anyway.
shortcut: done record is per task name, so a changed command still skips until --force, and records never expire.
Stdlib only; works on Windows, macOS and Linux.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


def resolve_program(name: str, cwd: Path) -> str:
    if name in ("python", "python3"):
        return sys.executable
    local = cwd / name
    if ("/" in name or os.sep in name) and local.is_file():
        return str(local.absolute())
    return shutil.which(name) or name


def remove_todo_match(todo_path: Path, needle: str) -> bool:
    if not needle or not todo_path.is_file():
        return False
    lines = todo_path.read_text(encoding="utf-8").splitlines(keepends=True)
    kept = [line for line in lines if needle not in line]
    if len(kept) == len(lines):
        return False
    todo_path.write_text("".join(kept), encoding="utf-8")
    return True


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Run a batch of local tasks and remove completed TODO lines.")
    parser.add_argument("config", type=Path, help="JSON file with {\"tasks\": [...]}")
    parser.add_argument("--todo", type=Path, help="Markdown TODO file to prune matching lines from on success")
    parser.add_argument("--stop-fast", action="store_true", help="Stop immediately on the first failed task")
    parser.add_argument("--dry-run", action="store_true", help="Show tasks without running them")
    parser.add_argument("--force", action="store_true", help="Run tasks even if they already have a done record")
    parser.add_argument("--done-dir", type=Path, default=Path(".toolkit/done"), help="Directory for per-task done records")
    parser.add_argument("--log-dir", type=Path, default=Path(".toolkit/logs"), help="Directory for batch logs")
    args = parser.parse_args(argv)

    if not args.config.is_file():
        print(f"Status: fail: config not found: {args.config}", file=sys.stderr)
        return 1

    data = json.loads(args.config.read_text(encoding="utf-8"))
    tasks = data.get("tasks", [])
    if args.dry_run:
        for i, task in enumerate(tasks, 1):
            print(f"{i}. {task['name']}: {' '.join(task['run'])}")
        print(f"Status: pass: {len(tasks)} task(s) (dry-run)")
        return 0

    args.log_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    batch_log = args.log_dir / f"todo-batch-{stamp}.log"
    failed = 0
    log_lines: list[str] = []

    for task in tasks:
        name = task["name"]
        record = args.done_dir / (re.sub(r"[^A-Za-z0-9._-]", "_", name) + ".json")
        if record.is_file() and not args.force:
            print(f"- skip {name} (already done; --force to rerun)", flush=True)
            continue
        cwd = Path(task.get("cwd", ".")).resolve()
        timeout = int(task.get("timeout", 300))
        prog, *rest = task["run"]
        cmd = [resolve_program(prog, cwd), *rest]
        started = time.monotonic()
        try:
            done = subprocess.run(
                cmd, cwd=cwd, env={**os.environ, **task.get("env", {})},
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
            )
            code, output = done.returncode, done.stdout + done.stderr
        except subprocess.TimeoutExpired:
            code, output = 124, f"Timed out after {timeout}s"
        except OSError as exc:
            code, output = 1, str(exc)

        elapsed = time.monotonic() - started
        pruned = False
        if code == 0:
            args.done_dir.mkdir(parents=True, exist_ok=True)
            record.write_text(json.dumps({"name": name, "finished_at": datetime.now().isoformat(timespec="seconds")}), encoding="utf-8")
        if code == 0 and args.todo and task.get("todo_match"):
            pruned = remove_todo_match(args.todo, task["todo_match"])
        status = "pass" if code == 0 else "FAIL"
        note = " (pruned TODO)" if pruned else ""
        print(f"- {status} {name} ({elapsed:.0f}s){note}", flush=True)
        log_lines.append(f"=== {name} [{status}] ({elapsed:.1f}s) ===\n{output}\n")
        if code != 0:
            failed += 1
            if args.stop_fast:
                break

    batch_log.write_text("\n".join(log_lines), encoding="utf-8")
    print(f"Status: {'pass' if not failed else f'fail: {failed} task(s)'} (log: {batch_log})")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
