#!/usr/bin/env python3
"""Run every check listed in gate.json, one line each. Full logs go to .toolkit/logs/.

    python3 path/to/gate.py [gate.json] [--fast] [--json] [step_name ...]  (run from your project root)
    python3 path/to/gate.py --mode plan --plan-file PLAN.md [--json]       (verify local path refs in a plan)

Each step is {"name": "...", "run": ["cmd", "arg"], "cwd": "optional", "env": {optional}, "fast": true/false}.
Pass --fast to run only steps marked "fast": true (or tagged "fast") for a quick inner-loop check.
Pass --json for a single unified machine-readable JSON verdict object.
Pass --mode plan --plan-file PATH to verify markdown links and backticked local paths without gate.json.
Pass one or more step names to run only those steps. Stdlib only; works on Windows, macOS and Linux.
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
from pathlib import Path
from urllib.parse import unquote

MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
BACKTICK_RE = re.compile(r"`([^`\n]+)`")
LOCAL_PATH_RE = re.compile(r"(?:^|(?<=[\s(\"'=]))((?:~/|\./|(?:tools|tests|docs)/)[^\s\"'<>|*?,;()]+)")
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
LINE_SUFFIX_RE = re.compile(r"(?:#L?\d+(?:-L?\d+)?|:\d+(?::\d+)?)$")


def is_fast(step: dict) -> bool:
    return bool(step.get("fast")) or "fast" in step.get("tags", [])


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run checks listed in gate.json")
    parser.add_argument("args", nargs="*", help="[gate.json] [step_name ...]")
    parser.add_argument("--config", "-c", type=Path, help="Path to gate.json")
    parser.add_argument("--fast", action="store_true", help="Run only fast steps (\"fast\": true)")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Print a single machine-readable JSON verdict")
    parser.add_argument("--mode", choices=["code", "plan"], default="code", help="Verification mode: code (default) or plan")
    parser.add_argument("--plan-file", type=Path, default=None, help="Markdown plan file to verify in --mode plan")
    ns = parser.parse_args(argv)
    rest = list(ns.args)
    if ns.mode == "plan":
        if ns.plan_file is None and rest:
            ns.plan_file = Path(rest.pop(0))
        ns.only = rest
        return ns
    if ns.config is None:
        if rest and (rest[0].endswith(".json") or Path(rest[0]).is_file()):
            ns.config = Path(rest.pop(0))
        else:
            ns.config = Path("gate.json")
    ns.only = rest
    return ns


def _make_verdict(steps: list[dict], failed: int, evidence: list[str], next_action: str) -> dict:
    status = "pass" if failed == 0 else "fail"
    return {
        "decision": status,
        "status": status,
        "failed": failed,
        "steps": steps,
        "evidence": evidence,
        "next_action": next_action,
    }


def _clean_ref_path(raw: str) -> str | None:
    s = raw.strip()
    if not s:
        return None
    if s.startswith("<") and s.endswith(">"):
        s = s[1:-1].strip()
    if s.startswith("file://"):
        s = unquote(s[len("file://"):])
    elif s.startswith("#") or SCHEME_RE.match(s):
        return None
    s = s.split("#", 1)[0].split("?", 1)[0]
    s = LINE_SUFFIX_RE.sub("", s)
    s = s.rstrip(".,;:)")
    if not s or any(tok in s for tok in ("<", ">", "*", "{", "}", "...")):
        return None
    return s


def extract_plan_paths(text: str) -> list[tuple[int, str]]:
    """Extract unique (line_number, raw_path) references from markdown links and backticked local paths."""
    found: list[tuple[int, str]] = []
    seen: set[str] = set()

    for lineno, line in enumerate(text.splitlines(), start=1):
        for match in MD_LINK_RE.finditer(line):
            target = match.group(1).strip()
            if not target:
                continue
            # Strip optional markdown link title: path "title" or path 'title'
            if " " in target and not target.startswith("<"):
                target = target.split()[0]
            cleaned = _clean_ref_path(target)
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                found.append((lineno, cleaned))

        for bt in BACKTICK_RE.finditer(line):
            span = bt.group(1)
            for pm in LOCAL_PATH_RE.finditer(span):
                cleaned = _clean_ref_path(pm.group(1))
                if cleaned and cleaned not in seen:
                    seen.add(cleaned)
                    found.append((lineno, cleaned))

    return found


def _path_exists(raw: str, base_cwd: Path, plan_dir: Path) -> bool:
    if raw.startswith("~/"):
        return Path(raw).expanduser().exists()
    p = Path(raw)
    if p.is_absolute():
        return p.exists()
    return (base_cwd / p).exists() or (plan_dir / p).exists()


def verify_plan(plan_file: Path | None, cwd: Path | None = None) -> tuple[int, dict]:
    started = time.monotonic()
    if plan_file is None:
        verdict = _make_verdict(
            steps=[{"name": "plan_file", "status": "fail", "seconds": round(time.monotonic() - started, 2)}],
            failed=1,
            evidence=["--plan-file PATH is required when using --mode plan"],
            next_action="Pass --plan-file PATH to gate.py --mode plan",
        )
        return 1, verdict

    base_cwd = (cwd or Path.cwd()).resolve()
    resolved_plan = plan_file if plan_file.is_absolute() else (base_cwd / plan_file)
    if not resolved_plan.is_file():
        verdict = _make_verdict(
            steps=[{"name": "plan_file", "status": "fail", "seconds": round(time.monotonic() - started, 2)}],
            failed=1,
            evidence=[f"Plan file not found: {plan_file}"],
            next_action=f"Check that {plan_file} exists and re-run gate.py --mode plan",
        )
        return 1, verdict

    text = resolved_plan.read_text(encoding="utf-8", errors="replace")
    refs = extract_plan_paths(text)
    plan_dir = resolved_plan.resolve().parent
    missing = [(lineno, raw) for lineno, raw in refs if not _path_exists(raw, base_cwd, plan_dir)]
    elapsed = round(time.monotonic() - started, 2)

    if missing:
        evidence = [f"L{lineno}: missing referenced path: {raw}" for lineno, raw in missing]
        verdict = _make_verdict(
            steps=[{"name": "plan_paths", "status": "fail", "seconds": elapsed}],
            failed=len(missing),
            evidence=evidence,
            next_action=f"Fix {len(missing)} missing path reference(s) in {plan_file} and re-run gate.py --mode plan",
        )
        return 1, verdict

    verdict = _make_verdict(
        steps=[{"name": "plan_paths", "status": "pass", "seconds": elapsed}],
        failed=0,
        evidence=[f"Verified {len(refs)} path reference(s) in {plan_file}"],
        next_action="All plan path references exist; ready to proceed.",
    )
    return 0, verdict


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


def _emit_error(msg: str, as_json: bool) -> int:
    if as_json:
        verdict = _make_verdict(steps=[], failed=1, evidence=[msg], next_action=msg)
        print(json.dumps(verdict))
    else:
        print(f"Status: fail: {msg}")
    return 1


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    args = parse_args(argv)

    if args.mode == "plan":
        code, verdict = verify_plan(args.plan_file)
        if args.as_json:
            print(json.dumps(verdict))
        else:
            step = verdict["steps"][0]
            label = "pass" if step["status"] == "pass" else "FAIL"
            print(f"- {label} {step['name']} ({step['seconds']:.0f}s)")
            if code != 0:
                for item in verdict["evidence"]:
                    print(f"  - {item}")
                print(f"Status: fail: {verdict['failed']} missing path(s)")
            else:
                print("Status: pass")
        return code

    if not args.config.is_file():
        return _emit_error(f"config not found: {args.config}", args.as_json)

    steps = json.loads(args.config.read_text(encoding="utf-8"))["steps"]
    if args.only:
        wanted = set(args.only)
        unknown = [name for name in args.only if name not in {s["name"] for s in steps}]
        if unknown:
            return _emit_error(f"unknown step(s): {', '.join(unknown)}", args.as_json)
        steps = [s for s in steps if s["name"] in wanted]
    elif args.fast:
        steps = [s for s in steps if is_fast(s)]
        if not steps:
            return _emit_error("no steps marked fast in gate.json", args.as_json)

    logs = Path(".toolkit/logs")
    logs.mkdir(parents=True, exist_ok=True)
    failed = 0
    step_results: list[dict] = []
    evidence: list[str] = []
    failed_names: list[str] = []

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
        elapsed = time.monotonic() - started
        log_path = logs / f"{step['name']}.log"
        log_path.write_text(text, encoding="utf-8")
        passed = code == 0
        failed += 0 if passed else 1
        step_results.append({"name": step["name"], "status": "pass" if passed else "fail", "seconds": round(elapsed, 2)})
        if not passed:
            failed_names.append(step["name"])
            tail = next((ln.strip() for ln in reversed(text.splitlines()) if ln.strip()), f"exit code {code}")
            evidence.append(f"{step['name']} failed ({log_path.as_posix()}): {tail[:200]}")
        if not args.as_json:
            print(f"- {'pass' if passed else 'FAIL'} {step['name']} ({elapsed:.0f}s)", flush=True)

    full = not args.only and not args.fast
    write_marker(full, failed)

    if args.as_json:
        if not failed:
            evidence = [f"All {len(step_results)} step(s) passed"]
            next_action = "All checks passed; ready to proceed."
        else:
            next_action = f"Fix failing step(s): {', '.join(failed_names)} and re-run gate.py"
        verdict = _make_verdict(step_results, failed, evidence, next_action)
        print(json.dumps(verdict))
    else:
        print(f"Status: {'pass' if not failed else f'fail: {failed} step(s)'}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
