#!/usr/bin/env python3
"""Run every check listed in gate.json, one line each. Full logs go to .toolkit/logs/.

    python3 path/to/gate.py [gate.json] [--fast] [step_name ...]     (run from your project root)

Each step is {"name": "...", "run": ["cmd", "arg"], "cwd": "optional", "env": {optional}, "fast": true/false}.
Pass --fast to run only steps marked "fast": true (or tagged "fast") for a quick inner-loop check.
Pass one or more step names to run only those steps. Stdlib only; works on Windows, macOS and Linux.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def is_fast(step: dict) -> bool:
    return bool(step.get("fast")) or "fast" in step.get("tags", [])


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run checks listed in gate.json")
    parser.add_argument("args", nargs="*", help="[gate.json] [step_name ...]")
    parser.add_argument("--config", "-c", type=Path, help="Path to gate.json")
    parser.add_argument("--fast", action="store_true", help="Run only fast steps (\"fast\": true)")
    ns = parser.parse_args(argv)
    rest = list(ns.args)
    if ns.config is None:
        if rest and (rest[0].endswith(".json") or Path(rest[0]).is_file()):
            ns.config = Path(rest.pop(0))
        else:
            ns.config = Path("gate.json")
    ns.only = rest
    return ns


def work_state(cwd: str | None = None) -> str:
    """A fingerprint of the files as they are right now (ignores .toolkit), so a later change can be noticed."""
    import hashlib
    def git(*a: str) -> str:
        return subprocess.run(["git", *a, "--", ".", ":(exclude).toolkit"], capture_output=True, text=True, cwd=cwd).stdout
    return hashlib.sha256((git("status", "--porcelain") + git("diff", "HEAD")).encode()).hexdigest()[:16]


def write_marker(full: bool, failed: int) -> None:
    """Record the last run so agent_hooks.py can tell whether a push follows a passing full gate."""
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain", "--", ".", ":(exclude).toolkit"], capture_output=True, text=True).stdout.strip())
    marker = {"time": time.time(), "head": head, "dirty": dirty, "state": work_state(), "full": full, "passed": failed == 0}
    Path(".toolkit/last-gate.json").write_text(json.dumps(marker) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    args = parse_args(argv)
    steps = json.loads(args.config.read_text(encoding="utf-8"))["steps"]
    if args.only:
        wanted = set(args.only)
        unknown = [name for name in args.only if name not in {s["name"] for s in steps}]
        if unknown:
            print(f"Status: fail: unknown step(s): {', '.join(unknown)}")
            return 1
        steps = [s for s in steps if s["name"] in wanted]
    elif args.fast:
        steps = [s for s in steps if is_fast(s)]
        if not steps:
            print("Status: fail: no steps marked fast in gate.json")
            return 1
    logs = Path(".toolkit/logs")
    logs.mkdir(parents=True, exist_ok=True)
    failed = 0
    for step in steps:
        started = time.monotonic()
        name, *rest = step["run"]
        cwd = Path(step.get("cwd", "."))
        local = cwd / name
        program = sys.executable if name in ("python", "python3") else (
            str(local.absolute()) if ("/" in name or os.sep in name) and local.is_file() else shutil.which(name) or name)
        try:
            done = subprocess.run([program, *rest], cwd=step.get("cwd", "."), env={**os.environ, **step.get("env", {})},
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
            code, text = done.returncode, done.stdout + done.stderr
        except OSError as exc:
            code, text = 1, str(exc)
        (logs / f"{step['name']}.log").write_text(text, encoding="utf-8")
        failed += code != 0
        print(f"- {'pass' if code == 0 else 'FAIL'} {step['name']} ({time.monotonic() - started:.0f}s)", flush=True)
    full = not args.only and not args.fast
    write_marker(full, failed)
    print(f"Status: {'pass' if not failed else f'fail: {failed} step(s)'}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
