#!/usr/bin/env python3
"""Tier-0 cross-repo audit sweep across all active ICM repositories.

Runs local git status, ICM stage checks, and gate.py across every active repo
under --root (0 cloud tokens) and emits one compact, priority-ranked report.

    python3 tools/sweep_all.py [--root ~/Developer] [--full | --no-gate] [--json] [--out report.md]

Stdlib only; works on Windows, macOS and Linux.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
SKIP_DIRS = {
    ".git", "node_modules", "target", "dist", "build", ".next",
    ".venv", "venv", "__pycache__", ".cache", "coverage",
}


def default_root() -> Path:
    dev = Path.home() / "Developer"
    return dev if dev.is_dir() else Path.cwd()


def is_git_worktree(repo_dir: Path) -> bool:
    return (repo_dir / ".git").is_file()


def discover_repos(root_dir: Path, skip: set[str], only: set[str]) -> list[Path]:
    """Return sorted active ICM repo directories under root_dir."""
    if not root_dir.is_dir():
        return []
    repos: list[Path] = []
    for entry in sorted(root_dir.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        if entry.name in skip or is_git_worktree(entry):
            continue
        if only and entry.name not in only:
            continue
        has_index = (entry / "icm" / "INDEX.md").is_file()
        has_agents = (entry / "AGENTS.md").is_file()
        if has_index or has_agents:
            repos.append(entry)
    return repos


def check_git_status(repo_dir: Path) -> tuple[str, int]:
    """Return (git_label, dirty_count) for repo_dir."""
    if not (repo_dir / ".git").exists():
        return "not-git", 0
    try:
        res = subprocess.run(
            ["git", "-C", str(repo_dir), "status", "--porcelain"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5,
        )
        if res.returncode != 0:
            return "git-error", 0
        lines = [line for line in res.stdout.splitlines() if line.strip()]
        return (f"dirty ({len(lines)})", len(lines)) if lines else ("clean", 0)
    except Exception:
        return "git-error", 0


def scan_icm_stages(repo_dir: Path) -> tuple[int, int]:
    """Count (icm_pass, icm_open) across output/check.md files."""
    passed = 0
    opened = 0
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
                opened += 1
    return passed, opened


def format_icm(passed: int, opened: int) -> str:
    if passed == 0 and opened == 0:
        return "-"
    if opened == 0:
        return f"{passed} pass"
    return f"{passed} pass / {opened} open"


def has_fast_steps(gate_file: Path) -> bool | None:
    """Return True if gate.json has fast steps, False if not, None on parse error."""
    try:
        data = json.loads(gate_file.read_text(encoding="utf-8"))
        steps = data.get("steps", [])
        return any(bool(s.get("fast")) or "fast" in s.get("tags", []) for s in steps)
    except Exception:
        return None


def parse_gate_output(output: str) -> tuple[int, list[str]]:
    """Extract (passed_count, failed_step_names) from gate.py stdout."""
    passed = 0
    failed: list[str] = []
    for line in output.splitlines():
        if line.startswith("- pass "):
            passed += 1
        elif line.startswith("- FAIL "):
            step_name = line[len("- FAIL "):].rsplit(" (", 1)[0].strip()
            if step_name:
                failed.append(step_name)
    return passed, failed


def run_repo_gate(repo_dir: Path, full: bool, no_gate: bool, timeout: int) -> dict:
    """Run gate.py for a single repo and return gate metrics."""
    gate_file = repo_dir / "gate.json"
    if not gate_file.is_file():
        return {"gate_status": "no-gate", "passed_steps": 0, "failed_steps": [], "duration_s": 0.0}
    if no_gate:
        return {"gate_status": "skipped", "passed_steps": 0, "failed_steps": [], "duration_s": 0.0}
    if not full:
        fast = has_fast_steps(gate_file)
        if fast is None:
            return {"gate_status": "fail", "passed_steps": 0, "failed_steps": ["gate.json"], "duration_s": 0.0}
        if not fast:
            return {"gate_status": "no-fast-steps", "passed_steps": 0, "failed_steps": [], "duration_s": 0.0}

    cmd = [sys.executable, str(TOOLS_DIR / "gate.py"), "gate.json"]
    if not full:
        cmd.append("--fast")

    started = time.monotonic()
    try:
        done = subprocess.run(
            cmd,
            cwd=repo_dir,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        duration_s = round(time.monotonic() - started, 1)
        passed_steps, failed_steps = parse_gate_output(done.stdout)
        status = "pass" if done.returncode == 0 else "fail"
        return {
            "gate_status": status,
            "passed_steps": passed_steps,
            "failed_steps": failed_steps,
            "duration_s": duration_s,
        }
    except subprocess.TimeoutExpired:
        return {
            "gate_status": "timeout",
            "passed_steps": 0,
            "failed_steps": ["timeout"],
            "duration_s": round(time.monotonic() - started, 1),
        }


def score_repo(gate_status: str, icm_open: int, dirty_count: int) -> tuple[int, str]:
    """Compute (score, priority_label) for sorting and triage."""
    score = 0
    priority = "OK"
    if gate_status in ("fail", "timeout"):
        score += 100
        priority = "P1"
    if icm_open > 0:
        score += 30 + min(icm_open, 20)
        if priority == "OK":
            priority = "P2"
    if dirty_count > 0:
        score += 10 + min(dirty_count, 20)
        if priority == "OK":
            priority = "P3"
    if gate_status == "no-gate":
        score += 2
    return score, priority


def audit_repo(repo_dir: Path, full: bool, no_gate: bool, timeout: int) -> dict:
    """Collect git, ICM, gate, and priority data for one repo."""
    git_label, dirty_count = check_git_status(repo_dir)
    icm_pass, icm_open = scan_icm_stages(repo_dir)
    gate = run_repo_gate(repo_dir, full=full, no_gate=no_gate, timeout=timeout)
    score, priority = score_repo(gate["gate_status"], icm_open, dirty_count)
    return {
        "name": repo_dir.name,
        "path": str(repo_dir),
        "priority": priority,
        "score": score,
        "gate_status": gate["gate_status"],
        "passed_steps": gate["passed_steps"],
        "failed_steps": gate["failed_steps"],
        "duration_s": gate["duration_s"],
        "git": git_label,
        "dirty_count": dirty_count,
        "icm_pass": icm_pass,
        "icm_open": icm_open,
        "icm": format_icm(icm_pass, icm_open),
    }


def summarize(records: list[dict]) -> dict[str, int]:
    counts = {"total": len(records), "P1": 0, "P2": 0, "P3": 0, "OK": 0}
    for r in records:
        counts[r["priority"]] += 1
    return counts


def render_markdown(records: list[dict], root_dir: Path, mode: str, stamp: str) -> str:
    counts = summarize(records)
    p1_count = counts["P1"]
    lines = [
        "# Sweep Report",
        (
            f"_{stamp} | root: `{root_dir}` | mode: `{mode}` | "
            f"{counts['total']} repos | {p1_count} P1 | {counts['P2']} P2 | "
            f"{counts['P3']} P3 | {counts['OK']} OK_"
        ),
        "",
        "| Pri | Repo | Gate | Failed steps | Git | ICM |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for r in records:
        failed_col = ", ".join(r["failed_steps"]) if r["failed_steps"] else "-"
        gate_col = f"{r['gate_status']} ({r['duration_s']}s)" if r["duration_s"] else r["gate_status"]
        lines.append(
            f"| {r['priority']} | `{r['name']}` | {gate_col} | {failed_col} | {r['git']} | {r['icm']} |"
        )
    lines.append("")
    status_line = "Status: pass" if p1_count == 0 else f"Status: fail: {p1_count} repo(s) failed gate"
    lines.append(status_line)
    return "\n".join(lines) + "\n"


def render_json(records: list[dict], root_dir: Path, mode: str, stamp: str) -> str:
    counts = summarize(records)
    payload = {
        "timestamp": stamp,
        "root": str(root_dir),
        "mode": mode,
        "summary": counts,
        "repos": records,
        "status": "pass" if counts["P1"] == 0 else "fail",
    }
    return json.dumps(payload, indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Tier-0 cross-repo audit sweep")
    parser.add_argument("--root", "--dev", dest="root", type=Path, default=default_root(),
                        help="Directory containing project repos")
    parser.add_argument("--skip", action="append", default=[], help="Repo folder name to skip (repeatable)")
    parser.add_argument("--only", action="append", default=[], help="Restrict sweep to repo name (repeatable)")
    parser.add_argument("--full", action="store_true", help="Run full gate.py instead of gate.py --fast")
    parser.add_argument("--timeout", type=int, default=60, help="Per-repo gate timeout in seconds (default: 60)")
    parser.add_argument("--no-gate", action="store_true", help="Skip running gate.py (git + ICM + gate-presence only)")
    parser.add_argument("--json", action="store_true", help="Output JSON instead of Markdown")
    parser.add_argument("--out", type=Path, help="Write report to PATH and print 1-line summary")
    args = parser.parse_args(argv)

    if not args.root.is_dir():
        print(f"Status: fail: root directory not found: {args.root}", file=sys.stderr)
        return 1

    repos = discover_repos(args.root, set(args.skip), set(args.only))
    records = [audit_repo(repo, full=args.full, no_gate=args.no_gate, timeout=args.timeout) for repo in repos]
    records.sort(key=lambda r: (-r["score"], r["name"]))

    mode = "no-gate" if args.no_gate else ("full" if args.full else "fast")
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    output = render_json(records, args.root, mode, stamp) if args.json else render_markdown(records, args.root, mode, stamp)

    counts = summarize(records)
    exit_code = 1 if counts["P1"] > 0 else 0

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding="utf-8")
        status_word = "pass" if exit_code == 0 else f"fail: {counts['P1']} P1"
        print(
            f"Wrote {args.out} ({counts['total']} repos: {counts['P1']} P1, "
            f"{counts['P2']} P2, {counts['P3']} P3, {counts['OK']} OK) — Status: {status_word}"
        )
    else:
        print(output, end="")

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
