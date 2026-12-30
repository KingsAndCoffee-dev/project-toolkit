#!/usr/bin/env python3
"""INIT: set the toolkit up for a project in one command.

    python3 toolkit/tools/init.py [--root .] [--hooks] [--yes] [--force] [--design NAME]
    python3 path/to/tools/init.py --install DEST [--profile core|agents|site|all]   (copy the toolkit into DEST/toolkit)

Detects what the project uses (npm test, ESLint, a build folder, Python tests, front-end source) and writes a
gate.json with matching steps, then records the KINGSGUARD baseline after you confirm you reviewed the instruction
files. --hooks also installs a git pre-commit hook and prints the Claude Code hook settings. Changes nothing outside
the project. Contacts nothing. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design_pick  # noqa: E402

TOOLKIT = Path(__file__).resolve().parent.parent
PROFILES = {
    "core": ["tools/gate.py", "tools/tree_check.py", "tools/instruction_check.py", "tools/secret_scan.mjs",
             "tools/lint_ratchet.py", "tools/ui_check.py", "tools/ui_render.cjs", "tools/design_scan.py", "tools/design_library.py", "tools/material_map.py",
             "tools/round_table.py", "tools/safe_push.py", "tools/merge_check.py", "tools/agent_hooks.py",
             "tools/init.py", "tools/design_pick.py", "tools/first_pour.py", "tools/toolkit.py", "tools/toolkit_ui.py", "tools/toolkit_ui.html",
             "Start-Toolkit.bat", "Start-Toolkit.command", "start-toolkit.sh", "tools/network_audit.py", "tools/network_allow.json",
             "docs", "templates/hooks", "templates/ci", "templates/ROUND-TABLE.md", "tests", "gate.example.json",
             "LICENSE", "README.md", "START-HERE.md", "CHANGELOG.md", "VERSION"],
    "agents": ["tools/library.py", "tools/answer_cache.py", "tools/lookup_hook.py", "tools/prompt_hook.py", "tools/enable_hooks.py", "design-library", "tools/house_blend.py", "tools/rules_court.py", "tools/review_trigger.py", "tools/called_it.py",
               "tools/house_rules.py", "tools/gemini_cli.py", "tools/todo_batch.py", "tools/folder_map_sync.py",
               "templates/AGENTS.md", "templates/barista", "templates/workflow", "templates/map"],
    "site": ["site-kit", "tools/button_map.cjs"],
}
PROFILES["all"] = [item for group in ("core", "agents", "site") for item in PROFILES[group]]


def unsafe_root_reason(path: Path, allow_user_dir: bool = False) -> str | None:
    """Return a reason if `path` is an OS system or user root folder that should not be treated as a project."""
    resolved = path.resolve()
    home = Path.home().resolve()
    if resolved == resolved.parent:
        return f"filesystem root ({resolved})"
    if not allow_user_dir:
        if resolved == home:
            return f"home directory ({resolved})"
        user_dirs = {"Desktop", "Documents", "Downloads", "Movies", "Music", "Pictures", "Public", "Library", "Applications", "AppData", "OneDrive"}
        if resolved.parent == home and resolved.name in user_dirs:
            return f"user system folder ({resolved})"
    if os.name == "nt":
        if len(resolved.parts) >= 2 and resolved.parts[1].lower() in {"windows", "program files", "program files (x86)", "programdata"}:
            return f"Windows system folder ({resolved})"
    else:
        for sys_dir in ("/System", "/Applications", "/Library", "/usr", "/bin", "/sbin", "/etc", "/opt"):
            if str(resolved) == sys_dir or str(resolved).startswith(sys_dir + "/"):
                return f"system folder ({resolved})"
        if str(resolved) in {"/var", "/private/var"} or str(resolved).startswith(str(home / "Library")):
            return f"system folder ({resolved})"
    return None


def install(dest: Path, profile: str) -> int:
    if reason := unsafe_root_reason(dest):
        print(f"Status: fail: refusing to install directly inside {reason}; choose a dedicated project subfolder.")
        return 1
    target = dest / "toolkit"
    for item in PROFILES[profile]:
        src = TOOLKIT / item
        if not src.exists():
            continue
        out = target / item
        out.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, out, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "node_modules", ".toolkit"))
        else:
            shutil.copy2(src, out)
    print(f"Copied the '{profile}' profile to {target}")
    return 0


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def detect(root: Path, tools: str) -> list[dict]:
    """Build gate steps from what the project actually has. `tools` is the toolkit path from the project root."""
    steps = [
        {"name": "tree", "fast": True, "run": ["python3", f"{tools}/tree_check.py"]},
        {"name": "instructions", "fast": True, "run": ["python3", f"{tools}/instruction_check.py"]},
    ]
    for check in steps:
        check["parallel"] = "structure"
    package = read_json(root / "package.json")
    deps = {**package.get("dependencies", {}), **package.get("devDependencies", {})}
    if (root / "node_modules" / ".bin" / "eslint").exists() or "eslint" in deps:
        steps.append({"name": "lint", "run": ["python3", f"{tools}/lint_ratchet.py"]})
    if package.get("scripts", {}).get("test") and "no test specified" not in package["scripts"]["test"]:
        steps.append({"name": "tests", "run": ["npm", "test"]})
    elif (root / "tests").is_dir() and any((root / "tests").glob("test*.py")):
        steps.append({"name": "tests", "run": ["python3", "-m", "unittest", "discover", "-s", "tests"]})
    for folder in ("src", "app", "web"):
        if (root / folder).is_dir() and any(p.suffix in {".css", ".tsx", ".jsx", ".vue", ".svelte", ".html"}
                                           for p in (root / folder).rglob("*") if "node_modules" not in p.parts):
            steps.append({"name": "ui", "fast": True, "run": ["python3", f"{tools}/ui_check.py", folder]})
            break
    for folder in ("dist", "build", "out"):
        if (root / folder).is_dir():
            steps.append({"name": "secrets", "run": ["node", f"{tools}/secret_scan.mjs", folder]})
            break
    return steps


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Set the toolkit up for a project.")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--hooks", action="store_true", help="install a git pre-commit hook and print Claude Code hook settings")
    parser.add_argument("--yes", action="store_true", help="skip the prompt: I reviewed the instruction files")
    parser.add_argument("--no-prompt", action="store_true", help="never ask a question (used by the window; Windows reports a closed input as a keyboard)")
    parser.add_argument("--force", action="store_true", help="overwrite an existing gate.json")
    parser.add_argument("--install", type=Path, metavar="DEST", help="copy the toolkit into DEST/toolkit and stop")
    parser.add_argument("--profile", choices=sorted(PROFILES), default="all")
    parser.add_argument("--design", metavar="NAME", help="copy that guide into the project as DESIGN.md (see design_pick.py list)")
    args = parser.parse_args(argv)
    if args.install:
        return install(args.install, args.profile)

    root = args.root.resolve()
    if reason := unsafe_root_reason(root):
        print(f"Status: fail: refusing to initialize inside {reason}; use a dedicated project subfolder.")
        return 1
    try:
        tools = (TOOLKIT / "tools").relative_to(root).as_posix()
    except ValueError:
        tools = (TOOLKIT / "tools").as_posix()
    if not (root / ".git").exists():
        print("Status: fail: run this from the project root (no .git here)")
        return 1

    if args.design:
        design_pick.main(["use", args.design, "--root", str(root)])
    gate = root / "gate.json"
    if gate.exists() and not args.force:
        print("gate.json already exists; kept (use --force to rewrite)")
    else:
        steps = detect(root, tools)
        gate.write_text(json.dumps({"required": [s["name"] for s in steps], "steps": steps}, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote gate.json with {len(steps)} step(s): {', '.join(s['name'] for s in steps)}")

    baseline = [s for s in subprocess.run(["git", "-C", str(root), "ls-files"], capture_output=True, text=True).stdout.splitlines()
                if Path(s).name in {"AGENTS.md", "CLAUDE.md", "GEMINI.md"} or s.startswith(".claude/")]
    if baseline:
        print("Instruction files to review before the baseline is recorded:\n  " + "\n  ".join(baseline))
        confirmed = args.yes
        if not confirmed and not args.no_prompt and sys.stdin.isatty():
            try:
                confirmed = input("Type yes once you have read them: ").strip() == "yes"
            except EOFError:  # Windows says a closed input (NUL) is a keyboard; treat it as "no answer"
                confirmed = False
        if confirmed:
            subprocess.run([sys.executable, str(TOOLKIT / "tools" / "instruction_check.py"), "--update-baseline"], cwd=root, check=True)
        else:
            print("Baseline not recorded. Review the files, then run instruction_check.py --update-baseline.")
    else:
        print("No instruction files tracked yet; copy templates/AGENTS.md when you want one.")

    if args.hooks:
        hook = root / ".git" / "hooks" / "pre-commit"
        if hook.exists():
            print("pre-commit hook already exists; left alone")
        else:
            body = (TOOLKIT / "templates" / "hooks" / "pre-commit").read_text(encoding="utf-8").replace("toolkit/tools", tools)
            with hook.open("w", encoding="utf-8", newline="\n") as _fh:

                _fh.write(body)
            hook.chmod(0o755)
            print("Installed .git/hooks/pre-commit")
        print("For Claude Code, merge templates/hooks/claude-settings.example.json into .claude/settings.json (a person should review it).")
    print("Status: pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
