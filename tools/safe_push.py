#!/usr/bin/env python3
"""SAFE PUSH: run gate checks, Round-Table check, preview unpushed commits, require typed 'yes', then push.

CONTACTS: your git remote, only when you type yes (a plain `git push`, never forced).

    python3 path/to/safe_push.py [--branch NAME] [--remote origin] [--gate gate.json] [--fast] [--skip-gate]

Pushes only the current branch. Never force-pushes. Stdlib only; works on Windows, macOS and Linux.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

GATE = Path(__file__).resolve().parent / "gate.py"
ROUND_TABLE = Path(__file__).resolve().parent / "round_table.py"


def git(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], check=False, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Run checks, preview commits, ask for typed yes, then push.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Git repository path (default: current dir)")
    parser.add_argument("--branch", help="Require being on this exact branch before pushing")
    parser.add_argument("--remote", default="origin", help="Git remote name (default: origin)")
    parser.add_argument("--gate", type=Path, help="Path to gate.json (default: <repo>/gate.json if present)")
    parser.add_argument("--fast", action="store_true", help="Pass --fast to gate.py")
    parser.add_argument("--skip-gate", action="store_true", help="Skip running gate.py before pushing")
    parser.add_argument("--round-table", action="store_true", help="Always run round_table.py even without ROUND-TABLE.md")
    parser.add_argument("--skip-round-table", action="store_true", help="Skip round_table.py check")
    args = parser.parse_args(argv)

    repo = args.repo.resolve()
    branch_res = git("rev-parse", "--abbrev-ref", "HEAD", cwd=repo)
    if branch_res.returncode != 0:
        print(f"Status: fail: not a git repository: {repo}", file=sys.stderr)
        return 1
    current = branch_res.stdout.strip()
    if current == "HEAD":
        print("Status: fail: detached HEAD; switch to a branch first.", file=sys.stderr)
        return 1
    if args.branch and current != args.branch:
        print(f"Status: fail: on '{current}', expected '{args.branch}'.", file=sys.stderr)
        return 1

    gate_file = args.gate or (repo / "gate.json")
    if not args.skip_gate and gate_file.is_file():
        print(f"== Running checks ({gate_file.name}) ==")
        cmd = [sys.executable, str(GATE), str(gate_file)]
        if args.fast:
            cmd.append("--fast")
        if subprocess.run(cmd, check=False, cwd=repo).returncode != 0:
            print(f"Not pushed: checks failed. See {repo / '.toolkit' / 'logs'}.", file=sys.stderr)
            return 1

    upstream = f"{args.remote}/{current}"
    has_upstream = git("rev-parse", "--verify", upstream, cwd=repo).returncode == 0
    if not args.skip_round_table and current in {"main", "master"} and ROUND_TABLE.is_file() and (args.round_table or (repo / "ROUND-TABLE.md").is_file()):
        base = upstream if has_upstream else f"{args.remote}/main"
        if git("rev-parse", "--verify", base, cwd=repo).returncode == 0:
            rt = subprocess.run([sys.executable, str(ROUND_TABLE), base], check=False, cwd=repo, capture_output=True, text=True)
            if rt.returncode != 0:
                print("== Round-Table HOLD: direct push to main blocked ==", file=sys.stderr)
                print(rt.stdout.strip(), file=sys.stderr)
                print("\nOpen a PR instead:\n  git checkout -b feat/<topic> && git push -u origin HEAD && gh pr create --fill", file=sys.stderr)
                return 1

    log_range = f"{upstream}..HEAD" if has_upstream else "HEAD"
    commits = git("log", "--oneline", "-n", "30", log_range, cwd=repo).stdout.strip()
    if not commits:
        print(f"Nothing to push: '{current}' is up to date with '{upstream}'.")
        return 0

    print(f"\n== Commits to push to {args.remote}/{current} ==")
    print(commits)
    print()
    if not sys.stdin or sys.stdin.closed or not sys.stdin.isatty():
        print("Status: fail: interactive confirmation required; run in a terminal.", file=sys.stderr)
        return 1
    try:
        answer = input(f"Push these to {args.remote} ({current})? Type yes to push: ").strip()
    except EOFError:
        print("Status: fail: interactive confirmation required; run in a terminal.", file=sys.stderr)
        return 1
    if answer != "yes":
        print("Not pushed.")
        return 0

    push = subprocess.run(["git", "push", args.remote, current], check=False, cwd=repo)
    if push.returncode != 0:
        print("Status: fail: git push failed.", file=sys.stderr)
        return push.returncode
    print("Status: pass: pushed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
