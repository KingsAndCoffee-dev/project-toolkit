#!/usr/bin/env python3
"""Run every check listed in gate.json, one line each. Full logs go to .toolkit/logs/.

    python3 path/to/gate.py [gate.json] [--fast] [--fix] [step_name ...]     (run from your project root)

Each step is {"name": "...", "run": ["cmd", "arg"], "fix": ["optional"], "hint": "optional", "cwd": "optional", "env": {optional}, "fast": true/false}.
Pass --fast to run only steps marked "fast": true (or tagged "fast") for a quick inner-loop check.
Pass --fix to run safe "fix" commands on failed steps and re-verify them once.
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
    parser.add_argument("--fix", action="store_true", help="Run safe fix commands on failed steps and re-verify")
    ns = parser.parse_args(argv)
    rest = list(ns.args)
    if ns.config is None:
        if rest and (rest[0].endswith(".json") or Path(rest[0]).is_file()):
            ns.config = Path(rest.pop(0))
        else:
            ns.config = Path("gate.json")
    ns.only = rest
    return ns


def run_cmd(cmd: list[str], step: dict) -> tuple[int, str]:
    name, *rest = cmd
    cwd = Path(step.get("cwd", "."))
    local = cwd / name
    program = sys.executable if name in ("python", "python3") else (
        str(local.absolute()) if ("/" in name or os.sep in name) and local.is_file() else shutil.which(name) or name)
    try:
        done = subprocess.run([program, *rest], cwd=step.get("cwd", "."), env={**os.environ, **step.get("env", {})},
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        return done.returncode, done.stdout + done.stderr
    except OSError as exc:
        return 1, str(exc)


def extract_hint(step: dict, output: str, used_fix: bool) -> str | None:
    if step.get("hint"):
        return str(step["hint"])
    for line in output.splitlines():
        if line.strip().lower().startswith("fix:"):
            return line.strip()[4:].strip()
    if step.get("fix") and not used_fix:
        return f"re-run with --fix {step['name']}"
    return None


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
    hints: list[tuple[str, str]] = []
    for step in steps:
        started = time.monotonic()
        code, text = run_cmd(step["run"], step)
        (logs / f"{step['name']}.log").write_text(text, encoding="utf-8")
        if code != 0 and args.fix and step.get("fix"):
            _, fix_text = run_cmd(step["fix"], step)
            (logs / f"{step['name']}.fix.log").write_text(fix_text, encoding="utf-8")
            code, text = run_cmd(step["run"], step)
            (logs / f"{step['name']}.log").write_text(text, encoding="utf-8")
            label = "fixed" if code == 0 else "STILL FAIL"
        else:
            label = "pass" if code == 0 else "FAIL"
        if code != 0:
            failed += 1
            hint = extract_hint(step, text, args.fix)
            if hint:
                hints.append((step["name"], hint))
        print(f"- {label} {step['name']} ({time.monotonic() - started:.0f}s)", flush=True)
    if hints:
        print("Next:")
        for name, hint in hints:
            print(f"  - {name}: {hint}")
    print(f"Status: {'pass' if not failed else f'fail: {failed} step(s)'}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
