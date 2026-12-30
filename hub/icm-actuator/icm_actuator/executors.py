from __future__ import annotations

import fnmatch
import os
import shutil
import time

import re
import shlex
import subprocess
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from .cartridges import Cartridge
from .icm_stage import write_check_file
from .safety import SAFE_ENV_TEMPLATE_RE, is_secret_path, redact_secrets, resolve_safe_path

SUMMARIZE_SKIP_CARTRIDGES = {
    "ai_todo_read",
    "folder_map_lookup",
    "royal_roast_library",
    "tk_library",
    "tk_answer_cache",
    "tk_stats",
    "tk_context_pack",
}
FAIL_LINE_RE = re.compile(
    r"(\bFAIL\b|\bERROR\b|\bWARN(?:ING)?\b|Status:\s*(?:fail|warn)|Traceback|AssertionError|✗|❌)",
    re.IGNORECASE,
)


@dataclass
class ExecutionResult:
    ok: bool
    output: str
    error: str = ""
    exit_code: int = 0


def _merge_defaults(cartridge: Cartridge, args: Dict[str, Any]) -> Dict[str, Any]:
    merged: Dict[str, Any] = {}
    for name, spec in cartridge.args.items():
        if name in args:
            merged[name] = args[name]
        elif spec.default is not None:
            merged[name] = spec.default
    return merged


def _resolve_arg_path(raw: str, cwd: Optional[Path]) -> Path:
    p = Path(raw).expanduser()
    if not p.is_absolute() and cwd is not None:
        p = cwd.expanduser() / p
    return p


def _exec_file_list(args: Dict[str, Any], cwd: Optional[Path] = None) -> ExecutionResult:
    target = _resolve_arg_path(str(args["path"]), cwd)
    if not target.exists():
        return ExecutionResult(False, "", f"Directory not found: {target}", 1)
    if not target.is_dir() and not args.get("contains"):
        return ExecutionResult(False, "", f"Not a directory: {target}", 1)
    limit = max(1, min(int(args.get("max_entries", 50)), 500))
    if args.get("contains"):
        return _find_text(target, str(args["contains"]), limit)
    if args.get("name"):
        return _find_files(target, str(args["name"]), limit)
    entries = sorted(p.name + ("/" if p.is_dir() else "") for p in target.iterdir())
    suffix = f"\n... ({len(entries) - limit} more)" if len(entries) > limit else ""
    return ExecutionResult(True, "\n".join(entries[:limit]) + suffix)


SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}


def _find_files(root: Path, pattern: str, limit: int, seconds: float = 10.0) -> ExecutionResult:
    hits, stop, note = [], time.monotonic() + seconds, ""
    wanted = pattern.lower()
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        hits += [(Path(folder) / n).relative_to(root).as_posix() for n in files if fnmatch.fnmatchcase(n.lower(), wanted)]
        if len(hits) >= limit:
            note = f"\n... (stopped at {limit} matches)"
            break
        if time.monotonic() > stop:
            note = "\n... (search timed out; results are incomplete)"
            break
    return ExecutionResult(True, ("\n".join(sorted(hits[:limit])) or f"No files named {pattern} under {root}") + note)


def _find_text(root: Path, text: str, limit: int, seconds: float = 10.0) -> ExecutionResult:
    """Lines holding `text` (plain words, any case) in one file or every file under a folder."""
    hits, stop, note, wanted = [], time.monotonic() + seconds, "", text.lower()

    def walk():
        if root.is_file():
            yield root
            return
        for folder, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            yield from (Path(folder) / n for n in sorted(files))

    for path in walk():
        if time.monotonic() > stop:
            note = "\n... (search timed out; results are incomplete)"
            break
        try:
            if is_secret_path(str(path)) or path.stat().st_size > 2_000_000:
                continue
            body = path.read_bytes()
        except OSError:
            continue
        if b"\0" in body[:4096]:
            continue
        name = path.name if root.is_file() else path.relative_to(root).as_posix()
        for number, line in enumerate(body.decode("utf-8", "replace").splitlines(), 1):
            if wanted in line.lower():
                hits.append(f"{name}:{number}: {line.strip()[:200]}")
        if len(hits) >= limit:
            note = f"\n... (stopped at {limit} matches)"
            break
    return ExecutionResult(True, ("\n".join(hits[:limit]) or f"No lines containing {text!r} under {root}") + note)


def _exec_disk_free(args: Dict[str, Any], cwd: Optional[Path] = None) -> ExecutionResult:
    target = _resolve_arg_path(str(args.get("path", ".")), cwd)
    use = shutil.disk_usage(target)
    return ExecutionResult(True, f"{use.free / 1e9:.1f} GB free of {use.total / 1e9:.1f} GB ({target.anchor or target})")


def _exec_file_read(args: Dict[str, Any], cwd: Optional[Path] = None) -> ExecutionResult:
    raw = str(args["path"])
    if is_secret_path(raw, cwd=cwd):
        return ExecutionResult(False, "", f"Blocked secret/credential file read: {raw}", 1)
    target = resolve_safe_path(raw, cwd=cwd)
    if not target.exists():
        return ExecutionResult(False, "", f"File not found: {target}", 1)
    if not target.is_file():
        return ExecutionResult(False, "", f"Not a file: {target}", 1)
    limit = max(1, min(int(args.get("max_lines", 120)), 1000))
    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    body = "\n".join(lines[:limit])
    if len(lines) > limit:
        body += f"\n... ({len(lines) - limit} more lines)"
    return ExecutionResult(True, body)


def _exec_file_write(args: Dict[str, Any], cwd: Optional[Path] = None) -> ExecutionResult:
    target = _resolve_arg_path(str(args["path"]), cwd)
    if target.exists() and not bool(args.get("overwrite", False)):
        return ExecutionResult(False, "", f"File exists and overwrite=false: {target}", 1)
    target.parent.mkdir(parents=True, exist_ok=True)
    content = str(args["content"])
    target.write_text(content, encoding="utf-8")
    return ExecutionResult(True, f"Wrote {len(content)} chars to {target}")


def check_staged_warnings(repo: Path) -> List[str]:
    """Warn if graphify-out or .env files are staged for commit."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "diff", "--cached", "--name-only"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except Exception:
        return []
    if proc.returncode != 0 or not proc.stdout.strip():
        return []
    warnings: List[str] = []
    for raw in proc.stdout.splitlines():
        norm = raw.strip().replace("\\", "/")
        if not norm:
            continue
        if norm.startswith("graphify-out/") or "/graphify-out/" in norm or norm == "graphify-out":
            warnings.append(f"WARNING: Generated file staged: {norm} (unstage graphify-out before commit)")
        elif re.search(r"(^|/)\.env(\.|$)", norm, re.IGNORECASE) and not SAFE_ENV_TEMPLATE_RE.search(norm):
            warnings.append(f"WARNING: Secret env file staged: {norm} (unstage .env before commit)")
    return warnings



def check_commit_scope(repo: Path, expected_files: str = "") -> ExecutionResult:
    """Compare dirty/staged files against expected job files and flag out-of-scope paths."""
    proc = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    if proc.returncode != 0:
        return ExecutionResult(False, "", proc.stderr.strip(), proc.returncode)

    dirty: List[str] = []
    for raw in proc.stdout.splitlines():
        if len(raw) < 4:
            continue
        path_part = raw[3:].strip()
        if " -> " in path_part:
            path_part = path_part.split(" -> ", 1)[1].strip()
        dirty.append(path_part.replace("\\", "/").strip('"'))

    expected = {
        tok.strip().replace("\\", "/").lstrip("./")
        for tok in re.split(r"[,\n]+", expected_files)
        if tok.strip()
    }
    in_scope = [f for f in dirty if not expected or f.lstrip("./") in expected]
    out_of_scope = [f for f in dirty if expected and f.lstrip("./") not in expected]
    warnings = check_staged_warnings(repo)

    lines: List[str] = []
    if not dirty:
        lines.append("CLEAN: No dirty or staged files.")
    else:
        if in_scope:
            lines.append(f"IN_SCOPE ({len(in_scope)}): " + ", ".join(in_scope))
        if out_of_scope:
            for f in out_of_scope:
                lines.append(f"OUT_OF_SCOPE: {f}")
    lines.extend(warnings)
    ok = (len(out_of_scope) == 0) and (len(warnings) == 0)
    err = "" if ok else f"{len(out_of_scope)} out-of-scope file(s), {len(warnings)} staged warning(s)."
    return ExecutionResult(ok, "\n".join(lines), err, 0 if ok else 1)


def _exec_git(args: Dict[str, Any], cwd: Optional[Path] = None) -> ExecutionResult:
    repo = _resolve_arg_path(str(args["repo_path"]), cwd)
    mode = str(args.get("mode", "status"))
    if mode == "commit_scope":
        return check_commit_scope(repo, str(args.get("expected_files", "")))
    cmd_map = {
        "status": ["git", "-C", str(repo), "status", "--short"],
        "diff": ["git", "-C", str(repo), "diff", "--stat"],
        "diff_names": ["git", "-C", str(repo), "diff", "--name-only"],
        "untracked": ["git", "-C", str(repo), "ls-files", "--others", "--exclude-standard"],
        "log": ["git", "-C", str(repo), "log", "-n", "5", "--oneline"],
        "branch": ["git", "-C", str(repo), "branch", "--show-current"],
    }
    if mode not in cmd_map:
        return ExecutionResult(False, "", f"Unsupported git mode: {mode}", 1)
    proc = subprocess.run(cmd_map[mode], capture_output=True, text=True, timeout=15)
    out = proc.stdout.strip()
    if proc.returncode == 0 and mode in ("status", "diff_names"):
        warnings = check_staged_warnings(repo)
        if warnings:
            warn_block = "\n".join(warnings)
            out = f"{out}\n{warn_block}" if out else warn_block
    return ExecutionResult(proc.returncode == 0, out, proc.stderr.strip(), proc.returncode)


def _exec_shell(args: Dict[str, Any], cwd: Optional[Path] = None) -> ExecutionResult:
    tokens = shlex.split(str(args["command"]).strip(), posix=(sys.platform != "win32"))
    if tokens and tokens[0] in ("python3", "python"):
        tokens[0] = sys.executable
    run_cwd = _resolve_arg_path(str(args.get("cwd", ".")), cwd)
    proc = subprocess.run(tokens, cwd=str(run_cwd), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    return ExecutionResult(proc.returncode == 0, proc.stdout.strip(), proc.stderr.strip(), proc.returncode)


def _exec_http(args: Dict[str, Any]) -> ExecutionResult:
    url = str(args["url"])
    method = str(args.get("method", "GET")).upper()
    body_str = str(args.get("body", ""))
    data = body_str.encode("utf-8") if body_str and method != "GET" else None
    headers = {"Content-Type": "application/json"} if data else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return ExecutionResult(True, resp.read().decode("utf-8", errors="replace")[:4000], "", 0)


def summarize_toolkit_output(stdout: str, stderr: str, exit_code: int, max_fail_lines: int = 20) -> str:
    """Condense verbose toolkit check output to PASS/FAIL plus status and failing lines."""
    combined = "\n".join(part for part in (stdout.strip(), stderr.strip()) if part)
    lines = [ln.rstrip() for ln in combined.splitlines() if ln.strip()]
    verdict = "PASS" if exit_code == 0 else f"FAIL (exit {exit_code})"
    if not lines:
        return verdict
    if len(lines) <= 6 and len(combined) <= 360:
        return f"{verdict}\n" + "\n".join(lines)

    status_lines = [ln for ln in lines if ln.lower().startswith("status:")]
    fail_lines = [ln for ln in lines if FAIL_LINE_RE.search(ln) and ln not in status_lines]

    out = [verdict]
    out.extend(status_lines[:3])
    if fail_lines:
        out.extend(fail_lines[:max_fail_lines])
        if len(fail_lines) > max_fail_lines:
            out.append(f"... ({len(fail_lines) - max_fail_lines} more issue lines)")
    elif not status_lines:
        out.extend(lines[-3:])
    return "\n".join(out)


def _should_summarize_toolkit(cartridge: Cartridge) -> bool:
    if cartridge.name in SUMMARIZE_SKIP_CARTRIDGES:
        return False
    return cartridge.domain == "royal_roast" or cartridge.name.startswith(("tk_", "royal_roast_", "gate_"))


SLOW_CARTRIDGES = {"soak_bench": 900, "screenshot": 900, "tool_research": 200, "tool_run": 300, "tool_run_change": 300}
TOOLKIT_PREFIX = "~/Downloads/project-toolkit-main/"


def _toolkit_path(raw: str) -> Path:
    """A ~ path; the toolkit is used from the folder beside this one when it is not in Downloads."""
    path = Path(raw).expanduser()
    if raw.startswith(TOOLKIT_PREFIX) and not path.exists():
        beside = Path(__file__).resolve().parents[2] / "project-toolkit" / raw[len(TOOLKIT_PREFIX):]
        if beside.exists():
            return beside
    return path


def _exec_template_cmd(cartridge: Cartridge, args: Dict[str, Any], cwd: Optional[Path] = None) -> ExecutionResult:
    if not cartridge.command_template:
        return ExecutionResult(False, "", f"Cartridge '{cartridge.name}' missing command_template", 1)
    effective_args = dict(args)
    if cwd is not None and effective_args.get("cwd") in (None, "."):
        effective_args["cwd"] = str(cwd)
    if "{cwd}" in cartridge.command_template:
        effective_args.setdefault("cwd", ".")
    cmd = []
    for part in cartridge.command_template:
        rendered = part.format(**{k: str(v) for k, v in effective_args.items()})
        if rendered.startswith("~/"):
            rendered = str(_toolkit_path(rendered))
        if rendered:
            cmd.append(rendered)
    if cmd and cmd[0] in ("python3", "python"):
        cmd[0] = sys.executable
    run_cwd = _resolve_arg_path(str(effective_args["cwd"]), cwd) if "cwd" in effective_args else cwd
    cmd_timeout = SLOW_CARTRIDGES.get(cartridge.name, 30)
    proc = subprocess.run(cmd, cwd=str(run_cwd) if run_cwd else None, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=cmd_timeout)
    out = proc.stdout.strip()
    err = proc.stderr.strip()
    if cartridge.name == "unittest_run":
        # unittest reports on stderr, including on success
        out = "\n".join(err.splitlines()[-20:])
    if _should_summarize_toolkit(cartridge):
        out = summarize_toolkit_output(out, err, proc.returncode)
    return ExecutionResult(proc.returncode == 0, out, err, proc.returncode)


def _redact_result(res: ExecutionResult) -> ExecutionResult:
    return ExecutionResult(
        ok=res.ok,
        output=redact_secrets(res.output),
        error=redact_secrets(res.error),
        exit_code=res.exit_code,
    )


def execute_cartridge(
    cartridge: Cartridge,
    raw_args: Dict[str, Any],
    cwd: Optional[Path] = None,
) -> ExecutionResult:
    res = _execute_cartridge_raw(cartridge, raw_args, cwd=cwd)
    return _redact_result(res)


def _execute_cartridge_raw(
    cartridge: Cartridge,
    raw_args: Dict[str, Any],
    cwd: Optional[Path] = None,
) -> ExecutionResult:
    args = _merge_defaults(cartridge, raw_args)
    ex = cartridge.executor
    try:
        if ex == "disk_free":
            return _exec_disk_free(args, cwd=cwd)
        if ex == "file_list":
            return _exec_file_list(args, cwd=cwd)
        if ex == "file_read":
            return _exec_file_read(args, cwd=cwd)
        if ex == "file_write":
            return _exec_file_write(args, cwd=cwd)
        if ex == "git":
            return _exec_git(args, cwd=cwd)
        if ex == "shell":
            return _exec_shell(args, cwd=cwd)
        if ex == "http":
            return _exec_http(args)
        if ex == "template_cmd":
            return _exec_template_cmd(cartridge, args, cwd=cwd)
        if ex == "icm_check":
            stage = _resolve_arg_path(str(args["stage_dir"]), cwd)
            p = write_check_file(stage, str(args["status"]), str(args["summary"]))
            return ExecutionResult(True, f"Wrote {p}")
        if ex == "macos_open":
            opener = "open" if sys.platform == "darwin" else ("xdg-open" if sys.platform.startswith("linux") else "explorer")
            proc = subprocess.run([opener, str(args["target"])], capture_output=True, text=True, timeout=10)
            return ExecutionResult(proc.returncode == 0, f"Opened {args['target']}", proc.stderr.strip(), proc.returncode)
        if ex == "macos_shortcut":
            proc = subprocess.run(["shortcuts", "run", str(args["name"])], input=str(args.get("input_text", "")), capture_output=True, text=True, timeout=30)
            return ExecutionResult(proc.returncode == 0, proc.stdout.strip(), proc.stderr.strip(), proc.returncode)
        return ExecutionResult(False, "", f"Unknown executor: {ex}", 1)
    except Exception as exc:
        return ExecutionResult(False, "", str(exc), 1)
