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
LOCAL_PATH_RE = re.compile(
    r"(?:^|(?<=[\s(\"'=]))((?:~/|\./|(?:tools|tests|docs)/)[^\s\"'<>|*?,;()]+)"
)
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
LINE_SUFFIX_RE = re.compile(r"(?:#L?\d+(?:-L?\d+)?|:\d+(?::\d+)?)$")


def is_fast(step: dict) -> bool:
    return bool(step.get("fast")) or "fast" in step.get("tags", [])


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run checks listed in gate.json")
    parser.add_argument("args", nargs="*", help="[gate.json] [step_name ...]")
    parser.add_argument("--config", "-c", type=Path, help="Path to gate.json")
    parser.add_argument(
        "--fast", action="store_true", help='Run only fast steps ("fast": true)'
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Print a single machine-readable JSON verdict",
    )
    parser.add_argument(
        "--mode",
        choices=["code", "plan"],
        default="code",
        help="Verification mode: code (default) or plan",
    )
    parser.add_argument(
        "--plan-file",
        type=Path,
        default=None,
        help="Markdown plan file to verify in --mode plan",
    )
    parser.add_argument(
        "--audit", type=Path, help="Inspect sibling projects without executing them"
    )
    parser.add_argument("--out", type=Path, default=Path(".toolkit/health.html"))
    parser.add_argument("--fresh", action="store_true", help="Ignore fast cache")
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


def _make_verdict(
    steps: list[dict], failed: int, evidence: list[str], next_action: str
) -> dict:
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
        s = unquote(s[len("file://") :])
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
            steps=[
                {
                    "name": "plan_file",
                    "status": "fail",
                    "seconds": round(time.monotonic() - started, 2),
                }
            ],
            failed=1,
            evidence=["--plan-file PATH is required when using --mode plan"],
            next_action="Pass --plan-file PATH to gate.py --mode plan",
        )
        return 1, verdict

    base_cwd = (cwd or Path.cwd()).resolve()
    resolved_plan = plan_file if plan_file.is_absolute() else (base_cwd / plan_file)
    if not resolved_plan.is_file():
        verdict = _make_verdict(
            steps=[
                {
                    "name": "plan_file",
                    "status": "fail",
                    "seconds": round(time.monotonic() - started, 2),
                }
            ],
            failed=1,
            evidence=[f"Plan file not found: {plan_file}"],
            next_action=f"Check that {plan_file} exists and re-run gate.py --mode plan",
        )
        return 1, verdict

    text = resolved_plan.read_text(encoding="utf-8", errors="replace")
    refs = extract_plan_paths(text)
    plan_dir = resolved_plan.resolve().parent
    missing = [
        (lineno, raw)
        for lineno, raw in refs
        if not _path_exists(raw, base_cwd, plan_dir)
    ]
    elapsed = round(time.monotonic() - started, 2)

    if missing:
        evidence = [
            f"L{lineno}: missing referenced path: {raw}" for lineno, raw in missing
        ]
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
        return subprocess.run(
            ["git", *a, "--", ".", ":(exclude).toolkit"],
            capture_output=True,
            text=True,
            cwd=cwd,
        ).stdout

    return hashlib.sha256(
        (git("status", "--porcelain") + git("diff", "HEAD")).encode()
    ).hexdigest()[:16]


def write_marker(full: bool, failed: int) -> None:
    """Record the last run so agent_hooks.py can tell whether a push follows a passing full gate."""
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True
    ).stdout.strip()
    dirty = bool(
        subprocess.run(
            ["git", "status", "--porcelain", "--", ".", ":(exclude).toolkit"],
            capture_output=True,
            text=True,
        ).stdout.strip()
    )
    marker = {
        "time": time.time(),
        "head": head,
        "dirty": dirty,
        "state": work_state(),
        "full": full,
        "passed": failed == 0,
    }
    Path(".toolkit/last-gate.json").write_text(
        json.dumps(marker) + "\n", encoding="utf-8"
    )


def _emit_error(msg: str, as_json: bool) -> int:
    if as_json:
        verdict = _make_verdict(steps=[], failed=1, evidence=[msg], next_action=msg)
        print(json.dumps(verdict))
    else:
        print(f"Status: fail: {msg}")
    return 1


PROFILES = {
    "base": ["tree", "secrets"],
    "site": ["tree", "secrets", "ui", "a11y"],
    "app": ["tree", "secrets", "tests", "build"],
    "library": ["tree", "secrets", "tests"],
    "toolkit": [
        "tree",
        "instruction",
        "budget",
        "network",
        "design",
        "tests",
        "secrets",
        "lint",
    ],
}


def validate(config):
    if (
        not isinstance(config, dict)
        or not isinstance(config.get("steps"), list)
        or not config["steps"]
    ):
        raise ValueError("Expected a nonempty steps array")
    names = set()
    for s in config["steps"]:
        if (
            not isinstance(s, dict)
            or not isinstance(s.get("name"), str)
            or not re.fullmatch(r"[\w][\w .()-]*", s["name"])
        ):
            raise ValueError("Missing or unsafe step name")
        n = s["name"].casefold().rstrip(". ")
        if n in names:
            raise ValueError("Duplicate step: " + n)
        names.add(n)

        def strings(v):
            return isinstance(v, list) and all(
                isinstance(a, str) and "\x00" not in a for a in v
            )

        if not strings(s.get("run")) or not s["run"] or not s["run"][0].strip():
            raise ValueError("Invalid command: " + n)
        if (
            not strings(s.get("tags", []))
            or type(s.get("fast", False)) != bool
            or not isinstance(s.get("cwd", "."), str)
        ):
            raise ValueError("Invalid options: " + n)
        env = s.get("env", {})
        if (
            not isinstance(env, dict)
            or not strings(list(env))
            or not strings(list(env.values()))
        ):
            raise ValueError("Invalid environment: " + n)
        t = s.get("timeout", 900)
        if type(t) not in (int, float) or not 0 < t <= 86400:
            raise ValueError("Invalid timeout: " + n)
        if (
            not isinstance(s.get("parallel", ""), str)
            or not strings(s.get("inputs", []))
            or any(not x.strip() for x in s.get("inputs", []))
        ):
            raise ValueError("Invalid parallel group or cache inputs: " + n)
    profile = config.get("profile")
    if profile is not None and (
        not isinstance(profile, str) or profile not in PROFILES
    ):
        raise ValueError("Unknown profile")
    required = config.get("required", [])
    if not isinstance(required, list) or not all(isinstance(x, str) for x in required):
        raise ValueError("Invalid required list")
    missing = set(PROFILES.get(profile, []) + required) - {
        s["name"] for s in config["steps"]
    }
    if missing:
        raise ValueError("Missing checks: " + ", ".join(sorted(missing)))
    return config["steps"]


def fingerprint(step):
    import hashlib

    h = hashlib.sha256()
    try:
        h.update(
            json.dumps(
                [step, sys.version, sys.executable, str(Path.cwd()), os.getenv("PATH")],
                sort_keys=True,
            ).encode()
        )
        h.update(Path(__file__).read_bytes())
        for pattern in step["inputs"]:
            files = sorted(p for p in Path(".").glob(pattern) if p.is_file())
            if not files:
                return None
            for p in files:
                h.update(json.dumps([str(p), p.stat().st_mode]).encode())
                h.update(hashlib.sha256(p.read_bytes()).digest())
        return h.hexdigest()
    except (OSError, ValueError, NotImplementedError):
        return None


def execute(step, cache):
    import signal

    started = time.monotonic()
    log = Path(".toolkit/logs") / (step["name"] + ".log")
    stamp = log.with_suffix(".digest")
    key = fingerprint(step) if cache and step.get("inputs") else None
    if key and stamp.is_file() and log.is_file() and stamp.read_bytes() == key.encode():
        return 0, "", 0.0, True
    if step.get("inputs"):
        stamp.write_bytes(b"")
    name, *rest = step["run"]
    local = Path(step.get("cwd", ".")) / name
    program = (
        sys.executable
        if name in ("python", "python3")
        else (
            str(local.absolute())
            if ("/" in name or os.sep in name) and local.is_file()
            else shutil.which(name) or name
        )
    )
    limit = step.get("timeout", 900)
    try:
        p = subprocess.Popen(
            [program, *rest],
            cwd=step.get("cwd", "."),
            env={**os.environ, **step.get("env", {})},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=os.name == "posix",
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        try:
            output = p.communicate(timeout=limit)[0]
            code = p.returncode
        except subprocess.TimeoutExpired:
            try:
                if os.name == "posix":
                    os.killpg(p.pid, signal.SIGKILL)
                else:
                    p.kill()
            except ProcessLookupError:
                pass
            p.stdout.close()
            p.wait(timeout=5)
            code, output = 124, f"Timed out after {limit}s"
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        code, output = 1, str(exc)
    log.write_text(output, encoding="utf-8")
    if code == 0 and key and fingerprint(step) == key:
        stamp.write_text(key)
    return code, output, time.monotonic() - started, False


def schedule(steps, cache):
    from concurrent.futures import ThreadPoolExecutor
    from itertools import groupby

    with ThreadPoolExecutor(max_workers=2) as pool:
        for group, items in groupby(steps, key=lambda s: s.get("parallel")):
            batch = list(items)
            run = lambda s: execute(s, cache)
            results = pool.map(run, batch) if group else map(run, batch)
            yield from zip(batch, results)


def audit(root, out):
    from html import escape
    from collections import defaultdict, deque

    rows = []
    usage = defaultdict(list)
    for folder in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if folder.is_symlink() or not folder.is_dir() or folder.name.startswith("."):
            continue
        cfg = folder / "gate.json"
        if not cfg.exists() and not (folder / ".git").exists():
            continue
        issues = []
        profile = "base"
        if (folder / "index.html").exists():
            profile = "site"
        elif (folder / "package.json").exists():
            profile = "app"
        elif (folder / "tests").is_dir():
            profile = "library"
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
            steps = validate(data)
            profile = data.get("profile") or profile
        except (OSError, ValueError) as exc:
            steps = []
            issues.append(
                "No gate" if not cfg.exists() else "Invalid gate · " + str(exc)[:100]
            )
        names = set()
        seen = set()
        for s in steps:
            names.add(s["name"])
            cmd = s["run"]
            if any(x.endswith("secret_scan.mjs") for x in cmd):
                names.add("secrets")
            if cmd[:2] == ["npm", "test"]:
                names.add("tests")
            if any(x.endswith("ui_check.py") for x in cmd):
                names.add("ui")
            signature = json.dumps(
                [cmd, s.get("cwd", "."), s.get("env", {})], sort_keys=True
            )
            if signature in seen:
                issues.append("Repeated command · " + s["name"])
            seen.add(signature)
            wd = folder / s.get("cwd", ".")
            if not wd.is_dir():
                issues.append("Missing working folder · " + s["name"])
            elif (
                cmd[0] in ("python", "python3", "node")
                and len(cmd) > 1
                and cmd[1].endswith((".py", ".js", ".mjs", ".cjs"))
            ):
                if not (wd / cmd[1]).is_file():
                    issues.append("Missing script · " + s["name"])
            elif "/" not in cmd[0] and not shutil.which(cmd[0]):
                issues.append("Check PATH · " + s["name"])
        if steps:
            for n in PROFILES[profile]:
                if n not in names:
                    issues.append("Review " + n)
            for tool in ("instruction_check.py", "lint_ratchet.py"):
                if not any(any(a.endswith(tool) for a in s["run"]) for s in steps):
                    if tool.startswith("lint") and "lint" in names:
                        continue
                    issues.append("Review " + tool.split(".")[0])
        history = folder / ".toolkit/gate-history.jsonl"
        latest = "No full run recorded"
        if history.is_file():
            try:
                with history.open(encoding="utf-8") as stream:
                    recent = deque(stream, maxlen=100)
                for line in recent:
                    run = json.loads(line)
                    if run["full"]:
                        latest = (
                            ("Failed" if run["failed"] else "Passed")
                            + " · "
                            + time.strftime("%b %d %H:%M", time.localtime(run["time"]))
                        )
                    for s in run["steps"]:
                        usage[str(s["tool"])].append(
                            (float(s["seconds"]), s["status"] == "fail", s["cached"])
                        )
            except (OSError, ValueError, TypeError, KeyError, OverflowError):
                issues.append("Unreadable history")
        rows.append([folder.name, profile, latest, issues])

    def cell(t):
        return "<td>" + escape(str(t)) + "</td>"

    def table(head, body):
        return (
            "<div><table><thead><tr>"
            + "".join("<th>" + h + "</th>" for h in head)
            + "</tr></thead><tbody>"
            + body
            + "</tbody></table></div>"
        )

    body = ""
    for name, profile, last, issues in sorted(
        rows, key=lambda r: (not r[2].startswith("Failed"), -len(r[3]))
    ):
        flag = (
            "bad"
            if last.startswith("Failed")
            or any(i.startswith(("No gate", "Invalid", "Missing")) for i in issues)
            else "warn"
            if issues or last.startswith("No")
            else "ok"
        )
        body += (
            f'<tr class="{flag}">'
            + "".join(
                map(
                    cell,
                    [
                        name,
                        profile,
                        last,
                        " · ".join(issues) or "No configuration gaps detected",
                    ],
                )
            )
            + "</tr>"
        )
    tools = ""
    for name, events in sorted(
        usage.items(), key=lambda pair: -sum(e[0] for e in pair[1])
    ):
        times = [t for t, f, c in events if not c]
        warning = "—"
        if len(times) >= 6 and sum(times[-3:]) > max(3, 1.5 * sum(times[-6:-3])):
            warning = "Slower · inspect"
        tools += (
            "<tr>"
            + "".join(
                map(
                    cell,
                    [
                        name,
                        len(times),
                        sum(f for t, f, c in events),
                        sum(c for t, f, c in events),
                        f"{sum(times):.2f}s",
                        warning,
                    ],
                )
            )
            + "</tr>"
        )
    page = (
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Royal Roast · Gate health</title>
<style>:root{--paper:#faf6ed;--ink:#25241e;--rule:#d7cdbd;--red:#a43421;--gold:#996510;--green:#116345}
body{background:var(--paper);color:var(--ink);max-width:1160px;margin:auto;padding:4vw;font:16px/1.5 system-ui}
header,th{font: bold 13px monospace;letter-spacing:.08em;text-transform:uppercase}header{border-top:7px solid;padding-top:12px}
h1,h2{font:normal clamp(36px,6vw,78px)/1 Georgia;margin:.6em 0 .3em}h2{font-size:36px;margin-top:1.4em}
div{overflow:auto}table{border-collapse:collapse;width:100%;text-align:left;font-size:14px}td,th{padding:12px;border-bottom:1px solid var(--rule);vertical-align:top}
th{background:var(--ink);color:var(--paper)}td:first-child{font-weight:bold;min-width:10em}td:last-child{min-width:16em}
.bad{border-left:5px solid var(--red)}.warn{border-left:5px solid var(--gold)}.ok{border-left:5px solid var(--green)}
input{padding:10px;border:1px solid;margin:10px 0;background:transparent;font:inherit;max-width:85%}</style>
<header>Royal Roast &nbsp; / &nbsp; Local quality report &nbsp; · &nbsp; """
        + time.strftime("%Y-%m-%d %H:%M")
        + """</header><h1>Gate health</h1>"""
    )
    page += f"<b>{len(rows)} projects · {sum(bool(r[3]) for r in rows)} with configuration findings</b>"
    page += "<p>Profiles compare step names. Review equivalent commands before adding checks. Last full runs are historical.</p>"
    page += '<label>Filter projects <input type="search" oninput="for(const r of document.querySelectorAll(\'table:first-of-type tbody tr[class]\'))r.hidden=!r.textContent.toLowerCase().includes(this.value.toLowerCase())"></label>'
    page += table(["Project", "Profile", "Last full run", "Findings"], body)
    page += "<h2>Where time goes</h2><p>Last 100 gate runs per project. Slowdown compares the last three executions with the prior three across projects.</p>"
    page += (
        table(["Command", "Runs", "Failures", "Cache hits", "Total", "Trend"], tools)
        if tools
        else "<p>No timing samples yet.</p>"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page + "</html>", encoding="utf-8")
    return rows


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    args = parse_args(argv)

    if args.audit:
        rows = audit(args.audit, args.out)
        print(
            json.dumps(rows) if args.as_json else f"{len(rows)} projects · {args.out}"
        )
        return 0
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

    Path(".toolkit").mkdir(exist_ok=True)
    Path(".toolkit/last-gate.json").write_text('{"passed":false,"full":false}\n')
    if not args.config.is_file():
        return _emit_error(f"config not found: {args.config}", args.as_json)

    try:
        steps = validate(json.loads(args.config.read_text(encoding="utf-8")))
    except (ValueError, OSError) as exc:
        Path(".toolkit").mkdir(exist_ok=True)
        write_marker(False, 1)
        return _emit_error(str(exc), args.as_json)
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

    for step, (code, text, elapsed, cached) in schedule(
        steps, args.fast and not args.fresh
    ):
        log_path = logs / f"{step['name']}.log"
        tool = step["run"]
        label = (
            Path(tool[1]).name
            if len(tool) > 1
            and tool[0] in ("python3", "python", "node")
            and tool[1].endswith((".py", ".js", ".mjs", ".cjs"))
            else Path(tool[0]).name
        )
        passed = code == 0
        failed += 0 if passed else 1
        step_results.append(
            {
                "cached": cached,
                "tool": label,
                "name": step["name"],
                "status": "pass" if passed else "fail",
                "seconds": round(elapsed, 2),
            }
        )
        if not passed:
            failed_names.append(step["name"])
            tail = next(
                (ln.strip() for ln in reversed(text.splitlines()) if ln.strip()),
                f"exit code {code}",
            )
            evidence.append(
                f"{step['name']} failed ({log_path.as_posix()}): {tail[:200]}"
            )
        if not args.as_json:
            print(
                f"- {'pass' if passed else 'FAIL'} {step['name']} ({elapsed:.0f}s)",
                flush=True,
            )

    full = (
        not args.only
        and not args.fast
        and args.config.resolve() == Path("gate.json").resolve()
    )
    ignore = Path(".toolkit/.gitignore")
    if not ignore.exists():
        ignore.write_text("/gate-history.jsonl\n/health.html\n/logs/*.digest\n")
    history = Path(".toolkit/gate-history.jsonl")
    with history.open("a", encoding="utf-8") as f:
        f.write(
            json.dumps(
                dict(time=time.time(), full=full, failed=failed, steps=step_results)
            )
            + "\n"
        )
    if (
        Path.cwd().parent == Path(__file__).resolve().parents[2]
        and Path(__file__).resolve().parents[1].name == "project-toolkit"
    ):
        try:
            audit(
                Path.cwd().parent,
                Path(__file__).resolve().parents[1] / ".toolkit/health.html",
            )
        except OSError as exc:
            print(f"Report unavailable: {exc}", file=sys.stderr)
    write_marker(full, failed)

    if args.as_json:
        if not failed:
            evidence = [f"All {len(step_results)} step(s) passed"]
            next_action = "All checks passed; ready to proceed."
        else:
            next_action = (
                f"Fix failing step(s): {', '.join(failed_names)} and re-run gate.py"
            )
        verdict = _make_verdict(step_results, failed, evidence, next_action)
        print(json.dumps(verdict))
    else:
        print(f"Status: {'pass' if not failed else f'fail: {failed} step(s)'}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
