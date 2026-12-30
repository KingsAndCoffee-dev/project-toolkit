"""What is hooked up on this computer, one command to hook it up, and updating the app in place."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List
from . import caps

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PARTS = (("orchestrator/dsm", "dsm"), ("orchestrator/ui", "ui"), ("orchestrator/run.py", "run.py"),
         ("orchestrator/worker.py", "worker.py"), ("icm-actuator/icm_actuator", "icm-actuator/icm_actuator"),
         ("icm-actuator/cartridges", "icm-actuator/cartridges"))
MARK = "## DSM is running on this computer"


def files(root: Path):
    for source, target in PARTS:
        base = root / source
        for path in sorted(base.rglob("*")) if base.is_dir() else [base]:
            if path.is_file() and "__pycache__" not in path.parts:
                yield path, Path(target) / path.relative_to(base) if base.is_dir() else Path(target)


def stage(root: Path, dest: Path) -> None:
    for path, target in files(root):
        (dest / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest / target)


def waiting_update(root: Path, app: Path) -> List[str]:
    """Files in the setup folder that differ from the installed app."""
    changed = []
    for path, target in files(root):
        other = app / target
        if not other.is_file() or hashlib.sha256(other.read_bytes()).digest() != hashlib.sha256(path.read_bytes()).digest():
            changed.append(target.as_posix())
    return changed


def stamp(app: Path) -> str:
    """One fingerprint of the installed app. It changing under a running dashboard means: restart needed."""
    digest = hashlib.sha256()
    for _, target in PARTS:
        base = app / target
        for path in sorted(base.rglob("*")) if base.is_dir() else [base]:
            if path.is_file() and "__pycache__" not in path.parts:
                digest.update(path.read_bytes())
    return digest.hexdigest()


def update(root: Path, home: Path, before=None) -> None:
    """Install the code in the setup folder, only if its tests pass. before() runs between the two."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(root / "icm-actuator"))
    python = Path(sys.executable).with_name("python.exe")
    done = subprocess.run([str(python if python.exists() else sys.executable), "-m", "unittest", "discover", "-s",
                           str(root / "orchestrator" / "tests"), "-q"], env=env, capture_output=True, text=True,
                          timeout=600, creationflags=_NO_WINDOW)
    if done.returncode:
        raise ValueError("Not updated: the tests failed. " + done.stderr[-600:])
    if before:
        before()
    stage(root, home / "app")


def restart(home: Path) -> None:
    """Start the installed app again a few seconds from now; the caller then shuts this one down."""
    later = "import subprocess,sys,time; time.sleep(3); subprocess.Popen([sys.executable, sys.argv[1], 'serve'])"
    subprocess.Popen([sys.executable, "-c", later, str(home / "app" / "run.py")], cwd=str(home / "app"),
                     creationflags=_NO_WINDOW | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))


def _json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except OSError:
        return ""


def _open(port: int) -> bool:
    with socket.socket() as probe:
        probe.settimeout(0.3)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def check(root: Path, home: Path, user: Path, others: List[dict] = ()) -> List[Dict[str, Any]]:
    """One entry for every piece: is it hooked up, what it does, and what to do if not."""
    claude = _json(user / ".claude" / "settings.json")
    hooks = json.dumps(claude.get("hooks", {}))
    server = _json(user / ".claude.json").get("mcpServers", {}).get("royal-roast-toolkit", {})
    startup = user / "AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Startup"
    connect = "Press “Connect this computer”."
    seen = max((o.get("seen", 0) for o in others), default=0)

    # The name stays as the program's own id; the title is what the page shows.
    titles = {"App is up to date": "DSM is the newest version",
              "Chats know DSM is here": "AI chats know about DSM",
              "Toolkit server": "AI chats can use your tools",
              "Prompt hooks": "Simple requests skip the paid AI",
              "Usage and notes hooks": "Notes and AI use are saved",
              "No permission prompt for the toolkit": "Your tools run without asking each time",
              "Local model bridge": "Link to the free AI",
              "Ollama": "Free AI program (Ollama)",
              "Starts at sign-in": "DSM starts when you sign in",
              "Codex": "Codex (a paid AI)",
              "Antigravity (Gemini)": "Antigravity (Google’s AI)",
              "Graphify": "Code maps (Graphify)",
              "Other PC has reported in": "Your other computer has checked in"}

    def item(name, ok, what, fix, button="", optional=False):
        return {"name": name, "title": titles.get(name, name), "ok": bool(ok), "what": what, "fix": "" if ok else fix,
                "button": "" if ok else button, "optional": optional}

    return [
        item("App is up to date", not waiting_update(root, home / "app"),
             "The DSM you are using is the newest one in your shared folder.", "Press Update. Nothing is downloaded.", "update"),
        item("Chats know DSM is here", MARK in _text(user / ".claude" / "CLAUDE.md"),
             "A short note that every new Claude chat reads.", connect, "connect"),
        item("Toolkit server", server.get("alwaysLoad"),
             "Every new chat gets your saved tools and can pass work to the free AI.", connect, "connect"),
        item("Prompt hooks", all(n in hooks for n in ("icm_route.py", "prompt_hook.py", "agent_hooks.py")),
             "Easy jobs, like listing files, are done by normal code. Matching tools are suggested.", connect, "connect"),
        item("Usage and notes hooks", "usage.py" in hooks,
             "Keeps your project notes during long chats and records how much AI you use.", connect, "connect"),
        item("No permission prompt for the toolkit", "mcp__royal-roast-toolkit" in claude.get("permissions", {}).get("allow", []),
             "Lets chats use your tools without a permission question every time.",
             "Only you can add this. In a Claude chat type /permissions and allow mcp__royal-roast-toolkit.", optional=True),
        item("Local model bridge", _open(9931), "Lets quick jobs use a small free AI.",
             "Press “Connect this computer”, then sign out of Windows and back in.", "connect"),
        item("Ollama", shutil.which("ollama") or (user / "AppData/Local/Programs/Ollama/ollama.exe").exists(),
             "The free program that runs AI on your own computer.", "Install it from ollama.com, then open this page again."),
        item("Starts at sign-in", (startup / "DSM Orchestrator.lnk").exists(), "DSM is already running when you sign in.",
             connect, "connect"),
        item("Codex", caps.find_codex() or shutil.which("codex"), "A second paid AI that writes code drafts.", "Install the Codex app and sign in.",
             optional=True),
        item("Antigravity (Gemini)", shutil.which("agy"), "Used for web research and longer drafts.",
             "Install Antigravity's agy command and sign in.", optional=True),
        item("Graphify", shutil.which("graphify"), "Draws a map of the code in each project.",
             "Run in PowerShell: python -m pip install graphifyy", optional=True),
        item("Other PC has reported in", time.time() - seen < 7 * 86400, "Shows the free AI on your other computer here.",
             "On the other computer, open the Setup page once. If it has no Setup page, run connect there.", optional=True),
    ]


def add_rules(user: Path, rules: str) -> List[str]:
    """Append the sections of rules.md that CLAUDE.md does not have yet. Nothing already there is changed."""
    path = user / ".claude" / "CLAUDE.md"
    old = _text(path)
    new = ["## " + part.strip() for part in rules.split("\n## ") if part.strip()]
    new[0] = new[0].replace("## ## ", "## ", 1)
    have = {line.split(" (")[0].strip() for line in old.splitlines() if line.startswith("## ")}
    missing = [part for part in new if part.splitlines()[0].split(" (")[0].strip() not in have]
    if missing:
        path.parent.mkdir(parents=True, exist_ok=True)
        if old:
            shutil.copy2(path, path.with_name("CLAUDE.md.bak-dsm"))
        path.write_text("\n\n".join(missing) + "\n\n" + old, encoding="utf-8")
    return [part.splitlines()[0][3:] for part in missing]


def add_team_rule(user: Path, rules: str) -> List[str]:
    """Codex and Antigravity read their own global file: give each the team section, once."""
    section = next(("## " + p.strip() for p in rules.split("\n## ") if p.startswith("Work as a team")), "")
    added = []
    for path in (user / ".codex" / "AGENTS.md", user / ".gemini" / "GEMINI.md"):
        old = _text(path)
        if section and section.splitlines()[0] not in old:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text((old.rstrip() + "\n\n" if old else "") + section + "\n", encoding="utf-8")
            added.append(path.name)
    return added


def connect(root: Path, home: Path, user: Path) -> List[str]:
    """Hook this computer up. Never adds a permission: that stays with the person."""
    update(root, home)
    said = ["app installed"]
    done = subprocess.run([sys.executable, str(root / "local-ai" / "setup_machine.py")], capture_output=True, text=True,
                          timeout=600, creationflags=_NO_WINDOW)
    said.append("toolkit and hooks connected" if not done.returncode else
                "local-ai/setup_machine.py did not finish: " + done.stderr.strip()[-300:])
    said += [f"rule added: {name}" for name in add_rules(user, (root / "orchestrator/dsm/rules.md").read_text(encoding="utf-8"))]
    said += [f"team rule added: {name}" for name in add_team_rule(user, (root / "orchestrator/dsm/rules.md").read_text(encoding="utf-8"))]
    claude_json, settings = user / ".claude.json", user / ".claude" / "settings.json"
    data = _json(claude_json)
    server = data.get("mcpServers", {}).get("royal-roast-toolkit")
    if server is not None:
        server["alwaysLoad"] = True
        claude_json.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    data = _json(settings)
    if "usage.py" not in json.dumps(data.get("hooks", {})):
        run = f'"{Path(sys.executable).with_name("python.exe").as_posix()}" "{(home / "app/dsm/usage.py").as_posix()}"'
        hooks = data.setdefault("hooks", {})
        hooks.setdefault("SessionStart", []).append(
            {"matcher": "startup|compact|clear", "hooks": [{"type": "command", "command": run + " notes", "timeout": 15}]})
        hooks.setdefault("Stop", []).append({"hooks": [{"type": "command", "command": run, "timeout": 20}]})
        settings.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        said.append("usage hooks added")
    shortcut = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               str(root / "orchestrator/install-autostart.ps1")], capture_output=True, text=True,
                              timeout=60, creationflags=_NO_WINDOW)
    said.append("starts at sign-in" if not shortcut.returncode else "sign-in shortcut failed")
    return said
