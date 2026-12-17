#!/usr/bin/env python3
"""MERGE CHECK: merge your branch onto a target branch in a test branch, run gate.py, log the result.

    python3 path/to/merge_check.py --base main [--ours feature] [--extra "fix/*"] [--setup "npm ci"]

Never pushes. Aborts cleanly on conflict. Writes a dated summary to --log (default .toolkit/merge-log.md).
Stdlib only; works on Windows, macOS and Linux.
"""

from __future__ import annotations

import argparse
import getpass
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

GATE = Path(__file__).resolve().parent / "gate.py"


def git(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def resolve_cmd(parts: list[str]) -> list[str]:
    if not parts:
        return parts
    prog = parts[0]
    if prog in ("python", "python3"):
        return [sys.executable, *parts[1:]]
    found = shutil.which(prog)
    return [found or prog, *parts[1:]]


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Test-merge branches in an isolated worktree, run gate.py, and log the result.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Git repository path (default: current dir)")
    parser.add_argument("--base", required=True, help="Target/upstream branch to merge onto (e.g. main)")
    parser.add_argument("--ours", help="Branch to merge in (default: current branch)")
    parser.add_argument("--remote", default="origin", help="Remote to fetch --base from (use '' to skip fetch)")
    parser.add_argument("--extra", action="append", default=[],
                        help="Optional local ref glob to also merge (e.g. 'fix/*'; repeatable)")
    parser.add_argument("--setup", help="Optional setup command after merge (e.g. 'npm ci --no-audit --no-fund')")
    parser.add_argument("--gate", type=Path, help="Path to gate.json (default: <worktree>/gate.json)")
    parser.add_argument("--fast", action="store_true", help="Pass --fast to gate.py")
    parser.add_argument("--log", type=Path, default=Path(".toolkit/merge-log.md"),
                        help="Markdown file to append merge results to")
    args = parser.parse_args(argv)

    repo = args.repo.resolve()
    dirty = git("status", "--porcelain", "--untracked-files=no", cwd=repo).stdout.strip()
    if dirty:
        print("Status: fail: uncommitted changes present; commit or stash them first.", file=sys.stderr)
        return 1

    ours = args.ours or git("rev-parse", "--abbrev-ref", "HEAD", cwd=repo).stdout.strip()
    if not ours or ours == "HEAD":
        print("Status: fail: could not determine source branch; pass --ours.", file=sys.stderr)
        return 1

    base_ref = args.base
    if args.remote:
        print(f"== Fetching {args.remote}/{args.base} ==")
        fetch = git("fetch", "-q", args.remote, f"+refs/heads/{args.base}:refs/remotes/{args.remote}/{args.base}", cwd=repo)
        if fetch.returncode != 0:
            print(f"Status: fail: fetch failed: {fetch.stderr.strip()}", file=sys.stderr)
            return 1
        base_ref = f"{args.remote}/{args.base}"

    extras: list[str] = []
    for pattern in args.extra:
        ref_pat = pattern if pattern.startswith("refs/") else f"refs/heads/{pattern}"
        out = git("for-each-ref", "--format=%(refname:short)", ref_pat, cwd=repo).stdout.splitlines()
        extras.extend(line.strip() for line in out if line.strip())

    safe_base = args.base.split("/")[-1]
    merge_branch = f"merge/{safe_base}-plus-tests"
    tmp_dir = tempfile.mkdtemp(prefix="toolkit-merge-")
    wt = Path(tmp_dir) / "worktree"
    print(f"== Building {merge_branch} = {base_ref} + {ours}" + (f" + {' '.join(extras)}" if extras else "") + " (isolated worktree) ==")
    try:
        add = git("worktree", "add", "--detach", str(wt), base_ref, cwd=repo)
        if add.returncode != 0:
            print(f"Status: fail: git worktree add failed: {add.stderr.strip()}", file=sys.stderr)
            return 1

        mg = git("merge", "-q", "--no-edit", ours, *extras, cwd=wt)
        if mg.returncode != 0:
            conflicts = git("diff", "--name-only", "--diff-filter=U", cwd=wt).stdout.strip()
            git("merge", "--abort", cwd=wt)
            print("Status: fail: merge conflict.")
            if conflicts:
                print(conflicts)
            return 1

        if args.setup:
            print(f"== Running setup: {args.setup} ==")
            setup_cmd = resolve_cmd(shlex.split(args.setup, posix=os.name != "nt"))
            if subprocess.run(setup_cmd, cwd=wt).returncode != 0:
                print("Status: fail: setup command failed.", file=sys.stderr)
                return 1

        gate_file = (args.gate if args.gate.is_absolute() else (wt / args.gate)) if args.gate else (wt / "gate.json")
        code = 0
        gate_out = ""
        if gate_file.is_file():
            print(f"== Running checks ({gate_file.name}) ==")
            cmd = [sys.executable, str(GATE), str(gate_file)]
            if args.fast:
                cmd.append("--fast")
            res = subprocess.run(cmd, cwd=wt, capture_output=True, text=True, encoding="utf-8", errors="replace")
            code = res.returncode
            gate_out = res.stdout + res.stderr
            print(gate_out, end="")

        base_sha = git("rev-parse", "--short", base_ref, cwd=repo).stdout.strip()
        ours_sha = git("rev-parse", "--short", ours, cwd=repo).stdout.strip()
        fails = [line.replace("- FAIL ", "  - ", 1) for line in gate_out.splitlines() if line.startswith("- FAIL ")]
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        user = getpass.getuser()
        entry = [
            "",
            f"## {stamp} merge-check ({user})",
            f"- Branch: `{merge_branch}` = `{args.base}` @ {base_sha} + `{ours}` @ {ours_sha}",
        ]
        if code == 0:
            entry.append("- Result: all tests pass")
        else:
            entry.append("- Result: FAIL")
            entry.extend(fails)
            entry.append("- Details: .toolkit/logs/<step>.log")

        log_path = args.log if args.log.is_absolute() else (repo / args.log)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write("\n".join(entry) + "\n")
        print(f"\nLogged to {log_path}. Nothing was pushed.")
        return code
    finally:
        git("worktree", "remove", "--force", str(wt), cwd=repo)
        git("worktree", "prune", cwd=repo)
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
