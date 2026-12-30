#!/usr/bin/env python3
"""TOOLBOX: find and run every toolkit tool, and keep what an assistant wrote as a tool for next time.

    python3 toolbox.py find "count lines per file type"
    python3 toolbox.py run NAME [args...]          read-only tools; --changes for ones that write, send or delete
    python3 toolbox.py capture TRANSCRIPT.jsonl    reusable scripts become tools, the rest are listed with a reason
    python3 toolbox.py list

Auto-made tools and the list live in DSM_HOME/toolbox (default ~/.dsm-orchestrator), one PC each, never synced.
Capture reads only commands and files the assistant itself wrote in your own chats. Stdlib only.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
SCRIPTS = {".py": "python", ".ps1": "powershell", ".sh": "bash", ".js": "node"}
MIN_LINES = 8
PEOPLE_ONLY = {("library.py", "approve"), ("library.py", "remove"), ("answer_cache.py", "verify")}
# A registry tool asks first when the actuator already says so, or when it can delete, fetch or push.
RISKY = re.compile(r"\.unlink\(|rmtree|os\.remove|urlopen|requests\.(get|post)|['\"]push['\"]|git push")
# An auto-made tool runs without asking only if it is Python that imports nothing but these and calls none of those.
READ_ONLY_IMPORTS = {"__future__", "sys", "re", "json", "pathlib", "collections", "argparse", "csv", "math", "datetime", "itertools",
                     "textwrap", "difflib", "ast", "hashlib", "statistics", "functools", "string", "fnmatch", "glob"}
WRITING_CALLS = {"write_text", "write_bytes", "write", "writelines", "unlink", "rmdir", "rename", "mkdir", "touch", "chmod", "dump",
                 "writer", "DictWriter", "symlink_to", "hardlink_to", "eval", "exec", "compile", "__import__", "getattr", "setattr"}
WALKS = re.compile(r"\brglob\(|\bglob\(|os\.walk|iterdir\(|git ls-files|Get-ChildItem")
ROUTINE = re.compile(r"^\s*(cd\b|git\b|(python\S*\s+)?(-m\s+)?(unittest|pytest)\b|python\S*\s+tools/gate\.py|npm (test|run)\b|npx tsc)")
KEPT = 200
MUTATING = {"safe_push.py", "enable_hooks.py", "init.py", "todo_batch.py", "folder_map_sync.py", "house_rules.py", "settings.py",
            "changelog_gen.py", "handoff_note.py", "gaps.py", "activity.py", "mcp_server.py", "toolkit_ui.py", "gemini_cli.py",
            "called_it.py", "round_table.py", "rules_court.py", "merge_check.py", "design_spec.py", "library.py",
            "worklog_add.py", "msi_run.py", "contact_sheet.py", "registry.py", "toolbox.py"}
SECRET = re.compile(r"sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY"
                    r"|(?i:(password|passwd|secret|api_?key|token))\s*[=:]\s*['\"][^'\"\s]{8,}['\"]")
READS = {"cd", "ls", "dir", "cat", "head", "tail", "grep", "rg", "sed", "awk", "wc", "find", "echo", "printf", "sort", "uniq", "cut", "tr",
         "pwd", "which", "date", "du", "df", "stat", "true", "test", "get-content", "get-childitem", "select-object", "select-string"}
GIT_READS = {"status", "log", "diff", "show", "branch", "remote", "rev-parse", "ls-files"}


def home() -> Path:
    return Path(os.environ.get("DSM_HOME") or Path.home() / ".dsm-orchestrator") / "toolbox"


def _load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")


def auto_tools() -> list[dict]:
    rows = [_load(p, None) for p in sorted((home() / "auto").glob("*.json"))]
    return [r for r in rows if r and (home() / "auto" / r["file"]).is_file()]


def not_made() -> list[dict]:
    rows = _load(home() / "not-made.json", {})
    return sorted((r for r in rows.values() if not r.get("gone")), key=lambda r: (-r["times"], -r["last"]))


def tools() -> list[dict]:
    """Every tool that can be run here: the registry's and the auto-made ones."""
    out = []
    for row in _load(TOOLS / "registry.json", {"tools": {}})["tools"].values():
        path = TOOLS / row["file"]
        if path.is_file() and row.get("status", "active") in ("active", "ok", ""):
            changes = row["file"] in MUTATING or bool(RISKY.search(path.read_text(encoding="utf-8", errors="replace")))
            out.append({"name": row["file"], "use_when": row["describer"], "changes": changes, "auto": False, "path": str(path)})
    for row in auto_tools():
        out.append({"name": row["name"], "use_when": row["use_when"], "changes": row["changes"], "auto": True,
                    "path": str(home() / "auto" / row["file"])})
    return out


def find(ask: str, limit: int = 5) -> list[dict]:
    import tool_first  # same matching the prompt hook uses

    by_name = {t["name"]: t for t in tools()}
    rows = [{"where": "tool", "name": t["name"], "what": t["use_when"],
             "strong": f"{Path(t['name']).stem.replace('_', ' ').replace('-', ' ')} {t['use_when']}", "weak": ""} for t in by_name.values()]
    return [by_name[r["name"]] for r in tool_first.match(ask, rows, limit)]


def run(name: str, args: str = "", cwd: Path | None = None, changes: bool = False, timeout: int = 280) -> tuple[int, str]:
    tool = next((t for t in tools() if name in (t["name"], Path(t["name"]).stem)), None)
    if not tool:
        return 2, f"No tool named {name}. Use tool_search to find one."
    words = [w[1:-1] if len(w) > 1 and w[0] == w[-1] and w[0] in "\"'" else w for w in shlex.split(args, posix=False)]
    if any((tool["name"], w) in PEOPLE_ONLY for w in words):
        return 2, "Only the person can do that, on the dashboard."
    if tool["changes"] and not changes:
        return 2, f"{tool['name']} can write, send or delete: run it with tool_run_change, which asks first."
    path = Path(tool["path"])
    kind = SCRIPTS.get(path.suffix, "python")
    start = {"python": [sys.executable], "powershell": ["pwsh", "-NoProfile", "-File"], "bash": ["bash"], "node": ["node"]}[kind]
    try:
        done = subprocess.run([*start, str(path), *words], cwd=str(cwd) if cwd else None, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, errors="replace", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, f"{tool['name']} did not finish: {exc}"
    text = (done.stdout + ("\n" + done.stderr if done.returncode else "")).strip()
    return done.returncode, "\n".join(text.splitlines()[-60:])


def _inline(command: str) -> str | None:
    """The Python inside `python - <<EOF` or `python -c "..."`, when the command carries one."""
    found = re.search(r"python[\d.]*\b[^\n]*<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)\n\1\b", command, re.S)
    if found:
        return found.group(2) + "\n"
    found = re.search(r"python[\d.]*\s+-c\s+(['\"])(.*?)(?<!\\)\1", command, re.S)
    return found.group(2) if found and found.group(2).count("\n") >= MIN_LINES else None


def _only_reads(command: str) -> bool:
    for part in re.split(r"\||&&|;|\n", command):
        words = part.split()
        if not words:
            continue
        first = words[0].lower()
        if first == "git" and any(w in GIT_READS for w in words[1:4]):
            continue
        if first not in READS:
            return False
    return True


def _changes(code: str, suffix: str) -> bool:
    if suffix != ".py":
        return True
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return True
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            if any(n.split(".")[0] not in READ_ONLY_IMPORTS for n in names):
                return True
        elif isinstance(node, ast.Call):
            func = node.func
            called = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if called in WRITING_CALLS or (called == "replace" and isinstance(func, ast.Attribute) and len(node.args) == 1):
                return True
            if called == "open":
                mode = [a for a in [*node.args[0 if isinstance(func, ast.Attribute) else 1:][:1],
                                    *(k.value for k in node.keywords if k.arg == "mode")]]
                if any(not isinstance(m, ast.Constant) or set(str(m.value)) & set("wax+") for m in mode):
                    return True
    return False


def _carried(code: str) -> int:
    """Characters of text written into a Python script, not counting its docstring."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return 0
    doc = len(ast.get_docstring(tree, clean=False) or "")
    return sum(len(n.value) for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)) - doc


def _why_not(code: str, suffix: str, said: str = "") -> str:
    """Empty when the script looks useful elsewhere; otherwise the plain reason it was not made a tool."""
    if suffix == ".py":
        try:
            ast.parse(code)
        except SyntaxError:
            return "It does not run on its own."
    if sum(1 for line in code.splitlines() if line.strip()) < MIN_LINES:
        return "Too short to be worth keeping."
    marks = {".py": r"sys\.argv|argparse", ".ps1": r"^\s*param\(|\$args\b", ".sh": r"\$[1@]\b", ".js": r"process\.argv"}
    takes_input = bool(re.search(marks[suffix], code, re.M))
    fixed_path = re.search(r"['\"](?:[A-Za-z]:[\\/]|/c/|/home/|~/)[^'\"\n]*['\"]", code)
    own_files = re.search(r"['\"][\w.\[\]-]*(?:[/\\][\w.\[\]*-]*)+\.\w{1,5}['\"]", code)
    if _carried(code) > 600:
        return "It carries one job's own text inside it."
    if re.search(r"\b\d+\b", said):
        return "It was written around particular items (its description names a number)."
    if fixed_path:
        return "It is tied to one file or folder on this computer."
    if own_files:
        return "It works on named files of one project."
    if not takes_input and not WALKS.search(code):
        return "It takes no input, so it only repeats one particular job."
    if not takes_input and re.search(r"write_text|\.write\(|Set-Content|writeFile", code):
        return "It edits files and takes no input, so it was one change."
    return ""


def _describe(code: str, fallback: str) -> str:
    try:
        doc = ast.get_docstring(ast.parse(code))
    except (SyntaxError, ValueError):
        doc = None
    comment = re.search(r"^\s*(?:#(?!!)|//)\s*(.{12,})$", code, re.M)
    return ((doc or "").strip().split("\n")[0] or fallback or (comment.group(1) if comment else "")).strip()[:160]


def _make(code: str, suffix: str, use_when: str) -> str:
    slug = "-".join(re.findall(r"[a-z0-9]+", use_when.lower())[:6])[:48] or "script"
    folder, name = home() / "auto", f"auto-{slug}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}{suffix}").write_text(code, encoding="utf-8")
    _save(folder / f"{name}.json", {"name": name, "file": f"{name}{suffix}", "use_when": use_when, "made": int(time.time()),
                                    "changes": _changes(code, suffix)})
    return name


def _one(tool: str, given: dict, rows: dict) -> None:
    code = suffix = command = None
    said = str(given.get("description", "")).strip()
    if tool == "Write":
        path = Path(str(given.get("file_path", "")))
        parts = {p.lower() for p in path.parts}
        if path.suffix not in SCRIPTS or parts & {"tests", "test"} or any((up / ".git").exists() for up in path.parents):
            return  # part of a project: it already has a home
        code, suffix, said = str(given.get("content", "")), path.suffix, path.stem.replace("_", " ").replace("-", " ")
    elif tool in ("Bash", "PowerShell"):
        command = str(given.get("command", ""))
        code, suffix = _inline(command), ".py"
        if code is None and (_only_reads(command) or len(re.split(r"\n|;|&&|\|", command.strip())) < 3):
            return
    else:
        return
    body = code if code is not None else command
    if SECRET.search(body) or SECRET.search(said):
        return
    key = hashlib.sha1(re.sub(r"\s+", " ", body).encode()).hexdigest()[:12]
    if key in rows:
        rows[key]["times"] += 1
        rows[key]["last"] = int(time.time())
        return
    if code is None and (not said or all(ROUTINE.match(part) or _only_reads(part) for part in re.split(r"\n|;|&&", command) if part.strip())):
        return  # everyday git and test runs are already actuator commands
    why = _why_not(code, suffix, said) if code is not None else "A string of shell commands, not a script that takes input."
    what = _describe(code, said) if code is not None else said
    if not why and not what:
        why = "Nothing says what it is for, so it could never be picked."
    row = {"id": key, "what": what or body.strip().split("\n")[0][:120], "why": why, "code": body[:6000],
           "suffix": suffix if code is not None else ".sh", "times": 1, "last": int(time.time())}
    if not why:
        _make(body, suffix, what)
        row["gone"] = True  # remembered so it is not made twice, hidden from the list
    elif why != "Too short to be worth keeping.":
        rows[key] = row
        return
    else:
        return
    rows[key] = row


def capture(transcript: Path) -> None:
    """Read only what is new since last time."""
    seen_path, rows_path = home() / "seen.json", home() / "not-made.json"
    seen, rows = _load(seen_path, {}), _load(rows_path, {})
    key = Path(transcript).name
    since = seen.setdefault("since", time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()))  # no back-filling old chats
    with open(transcript, "rb") as handle:
        handle.seek(seen.get(key, 0))
        for raw in handle:
            if not raw.endswith(b"\n"):
                break
            seen[key] = seen.get(key, 0) + len(raw)
            if b'"tool_use"' not in raw:
                continue
            try:
                line = json.loads(raw)
                if str(line.get("timestamp") or since) < since:
                    continue
                content = line["message"]["content"]
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "tool_use":
                        _one(block["name"], block.get("input") or {}, rows)
            except (ValueError, KeyError, TypeError, OSError):
                continue
    newest = sorted((k for k, r in rows.items() if not r.get("gone")), key=lambda k: -rows[k]["last"])
    for old in newest[KEPT:]:
        del rows[old]
    _save(rows_path, rows)
    _save(seen_path, seen)


def decide(ident: str, action: str) -> str:
    """The person's choice: make a listed one into a tool, dismiss it, or remove an auto-made tool."""
    if action == "remove":
        if not re.fullmatch(r"auto-[a-z0-9-]+", ident):
            raise ValueError("Only auto-made tools can be removed here.")
        for path in (home() / "auto").glob(ident + ".*"):
            path.unlink()
        return "removed"
    rows = _load(home() / "not-made.json", {})
    row = rows.get(ident)
    if not row or action not in ("make", "dismiss"):
        raise ValueError("That item is not on the list.")
    if action == "make":
        _make(row["code"], row["suffix"], row["what"])
    row["gone"] = True
    _save(home() / "not-made.json", rows)
    return action


def main(argv: list[str]) -> int:
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if len(argv) >= 2 and argv[0] == "find":
        print("\n".join(f"{t['name']}{' (asks first)' if t['changes'] else ''}: {t['use_when']}" for t in find(" ".join(argv[1:])))
              or "No tool fits.")
        return 0
    if len(argv) >= 2 and argv[0] == "run":
        changes = "--changes" in argv[:3]
        rest = [a for a in argv[1:] if not (a == "--changes" and changes)]
        code, out = run(rest[0], " ".join(rest[1:]), changes=changes)
        print(out)
        return code
    if len(argv) == 2 and argv[0] == "capture":
        capture(Path(argv[1]))
        return 0
    if argv[:1] == ["list"]:
        print("\n".join(f"{t['name']}: {t['use_when']}" for t in tools()))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.path.insert(0, str(TOOLS))
    sys.exit(main(sys.argv[1:]))
