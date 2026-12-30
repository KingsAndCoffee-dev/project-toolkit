#!/usr/bin/env python3
"""TOOLKIT: the one command. Plain words, no jargon, every problem ends with what to do next.

CONTACTS: nothing. It only runs the other tools in this folder on the project you point it at.

    python3 toolkit.py              show a short menu
    python3 toolkit.py setup        get a project ready (asks before it records anything)
    python3 toolkit.py check        run every check and explain what it found
    python3 toolkit.py review       look at the files that tell AI tools how to behave, and approve them
    python3 toolkit.py ready        is my work safe to share?
    python3 toolkit.py health       is the protection still working, or has it quietly decayed?
    python3 toolkit.py guide        how it works, and what to do at each stage of a project
    python3 toolkit.py open         open the point-and-click window in your browser
    python3 toolkit.py --folder PATH ...   work on another folder (default: the current one)

Every action returns the same shape (see Result) so the terminal and the window say the same thing. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
INSTRUCTION_NAMES = {"AGENTS.md", "CLAUDE.md", "GEMINI.md"}
MAX_SHOWN = 6000


def item(level: str, title: str, why: str = "", fix: str = "", kind: str = "") -> dict:
    """level: good | warn | bad. kind "approval" marks a job only a person can do (an AI must never approve its own rules)."""
    return {"level": level, "title": title, "why": why, "fix": fix, "kind": kind}


def result(headline: str, items: list[dict], **extra: object) -> dict:
    bad = any(i["level"] == "bad" for i in items)
    warn = any(i["level"] == "warn" for i in items)
    return {"ok": not bad, "status": "bad" if bad else "warn" if warn else "good", "headline": headline, "items": items, **extra}


def sh(cmd: list[str], root: Path, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def tool(name: str, *args: str, root: Path) -> subprocess.CompletedProcess:
    return sh([sys.executable, str(TOOLS / name), *args], root)


def is_git(root: Path) -> bool:
    return sh(["git", "rev-parse", "--is-inside-work-tree"], root).returncode == 0


def instruction_files(root: Path) -> list[str]:
    listed = sh(["git", "ls-files", "--cached", "--others", "--exclude-standard"], root).stdout.splitlines()
    return sorted(n for n in listed if Path(n).name in INSTRUCTION_NAMES or n.startswith(".claude/") and n.endswith(".md"))


# ---------------------------------------------------------------- plain-language translation

EXPLAIN = [
    (re.compile(r"no reviewed baseline yet"),
     lambda m: item("warn", "Your AI instruction files have not been approved yet",
                    "These files tell AI tools how to behave. You should read them once and say they are fine.",
                    "Choose \"Read and approve AI rules\".", "approval")),
    (re.compile(r"^(?P<f>.+?): changed since the last review"),
     lambda m: item("bad", f"{m['f']} was changed since you last approved it",
                    "That file steers AI tools. If you did not change it, an AI or another person did.",
                    "Choose \"Read and approve AI rules\", read what it says now, and approve it only if it looks right.", "approval")),
    (re.compile(r"^(?P<f>.+?):(?P<n>\d+): hidden characters"),
     lambda m: item("bad", f"{m['f']} (line {m['n']}) has invisible characters",
                    "Invisible text can hide instructions that you cannot see but an AI can.",
                    "Delete that line and type it again, or ask an AI to rewrite the file from scratch.")),
    (re.compile(r"^(?P<f>.+?):(?P<n>\d+): turns permission checks off"),
     lambda m: item("bad", f"{m['f']} (line {m['n']}) switches off the AI's safety prompts",
                    "With that on, an AI can do things without asking you first.", "Remove that line.")),
    (re.compile(r"^(?P<f>.+?):(?P<n>\d+): prompt-injection phrase"),
     lambda m: item("bad", f"{m['f']} (line {m['n']}) tries to override earlier instructions",
                    "Text like \"ignore previous instructions\" is a known trick to take control of an AI.", "Remove that line.")),
    (re.compile(r"^(?P<f>.+?):(?P<n>\d+): download piped to a shell"),
     lambda m: item("bad", f"{m['f']} (line {m['n']}) runs a download without looking at it",
                    "That pattern installs whatever a website sends, sight unseen.", "Remove it, or download the file and read it first.")),
    (re.compile(r"stray new file[^:]*: (?P<f>.+)"),
     lambda m: item("warn", f"{m['f']} is an untracked copy or log file",
                    "Leftover copies and logs clutter commits, though active apps or OS processes may still use them.",
                    "Leave it alone if an app or process uses it, and add its name to .gitignore.")),
    (re.compile(r"stray or secret-looking new file: (?P<f>.+)"),
     lambda m: item("bad", f"{m['f']} looks like a password file, key, or leftover copy",
                    "Files like this must never be shared; they can give strangers access to your accounts.",
                    "Do not share it. Move it out of the repo or add its name to a file called .gitignore.")),
    (re.compile(r"^(?P<f>.+?):(?P<n>\d+): (?:trailing whitespace|new blank line)"),
     lambda m: item("warn", f"{m['f']} (line {m['n']}) has stray spaces", "Harmless, but it makes later changes messy.", "Ask your AI to tidy it.")),
    (re.compile(r"^(?P<f>.+?):(?P<n>\d+): leftover (?:merge )?conflict marker"),
     lambda m: item("bad", f"{m['f']} (line {m['n']}) has a leftover merge marker (<<<<<<<)",
                    "Two versions of the file were joined badly and the file is probably broken.", "Open it, keep the version you want, delete the marker lines.")),
    (re.compile(r"^(?P<rule>PILL|GRADIENT|EMOJI|FILLER_COPY|HARDCODED_COLOR|FOCUS|MOTION|RADIUS)\b.*?\bfix: (?P<fix>.+)$"),
     lambda m: item("warn", f"Design check: {m['rule'].lower().replace('_', ' ')}", "This makes the page look generic or hard to use.", m["fix"])),
    (re.compile(r"protected file: gate\.json$"),
     lambda m: item("warn", "Your checklist (gate.json) is new or changed",
                    "It decides what gets checked, so a person should look at it once. This is expected right after setup.",
                    "Look it over, then save it (commit) so it counts as reviewed.")),
    (re.compile(r"protected file: (?P<f>.+)"),
     lambda m: item("bad", f"{m['f']} is a sensitive file", "Changes to it should be checked by a person before they are shared.", "Have someone look at the change first.")),
    (re.compile(r"too big: (?P<n>\d+) (?P<what>files|lines)"),
     lambda m: item("warn", f"This change is large ({m['n']} {m['what']})", "Big changes hide mistakes.", "Split it into smaller pieces.")),
    (re.compile(r"file deleted: (?P<f>.+)"),
     lambda m: item("warn", f"{m['f']} was deleted", "Deleting is hard to undo.", "Make sure you meant to remove it.")),
    (re.compile(r"binary file: (?P<f>.+)"),
     lambda m: item("warn", f"{m['f']} is not a text file", "These cannot be read line by line, so nobody can check them.", "Make sure you know where it came from.")),
]


def explain(text: str) -> list[dict]:
    items, seen = [], set()
    for line in text.splitlines():
        line = line.strip().lstrip("- ").strip()
        if not line or line.startswith(("Status:", "HOLD", "PUSH")):
            continue
        if re.search(r"\.toolkit/(last-gate\.json|lookup-seen\.json|library-log\.jsonl|answers/|rules-court/)", line):
            continue  # the toolkit's own run records change every time; they are not a risk
        for pattern, build in EXPLAIN:
            found = pattern.search(line)
            if found:
                entry = build(found)
                if entry["title"] not in seen:
                    seen.add(entry["title"])
                    items.append(entry)
                break
    return items


def ai_message(items: list[dict]) -> str:
    """Words a person can paste to their AI, so they never have to translate the problem themselves."""
    problems = [i for i in items if i["level"] != "good" and i.get("kind") != "approval"]
    if not problems:
        return ""
    lines = "\n".join(f"- {i['title']}. {i['fix']}".strip() for i in problems)
    return ("My safety checker found these problems:\n" + lines +
            "\n\nPlease fix them one at a time and tell me what you changed. Do not edit AGENTS.md, CLAUDE.md, GEMINI.md "
            "or any .env file unless I say so, and do not turn off any check.")


# ---------------------------------------------------------------- actions

def need_project(root: Path) -> dict | None:
    if not root.is_dir():
        return result("That folder does not exist", [item("bad", f"{root} is not a folder", fix="Check the spelling, or pick the folder again.")])
    if not is_git(root):
        return result("This folder is not set up yet", [item("warn", "This folder is not being tracked yet",
                      "The checks need to see what changed, so the folder has to be tracked.", "Choose \"Set up this project\"; it does this for you.")], needs="setup")
    return None


ORDER = ["setup", "review", "check", "ready"]


def go_after(step: str, success: bool) -> str:
    """The step to offer once `step` finished. Empty means: nothing more to do."""
    if not success:
        return ""
    return {"setup": "check", "review": "check", "check": "ready"}.get(step, "")


def gate_passed(root: Path) -> bool:
    """True only for a full, passing gate run on this exact commit, recently (the push guard is stricter and also needs a clean commit)."""
    try:
        info = json.loads((root / ".toolkit" / "last-gate.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    head = sh(["git", "rev-parse", "HEAD"], root).stdout.strip()
    import gate
    return bool(info.get("full") and info.get("passed") and info.get("head") == head
                and info.get("state") == gate.work_state(str(root)) and time.time() - float(info.get("time", 0)) <= 3600)


def status(root: Path) -> dict:
    """Where this project is on the way to "safe to share", so the window can point at one next step."""
    exists = root.is_dir()
    git = exists and is_git(root)
    gate = git and (root / "gate.json").is_file()
    files = instruction_files(root) if git else []
    approved = bool(files) and gate and tool("instruction_check.py", root=root).returncode == 0
    passed = git and gate_passed(root)
    state = {"setup": "done" if gate else "todo",
             "review": "skip" if not files else "done" if approved else "todo",
             "check": "done" if passed else "todo", "ready": "todo"}
    nxt = "folder" if not exists else next((k for k in ORDER[:3] if state[k] == "todo"), "ready")
    return {"folder": str(root), "exists": exists, "git": git, "gate": gate, "ai_files": files, "state": state, "next": nxt}


def setup(root: Path, confirmed: bool = False, hooks: bool = True) -> dict:
    if not root.is_dir():
        return need_project(root)  # type: ignore[return-value]
    import init
    if reason := init.unsafe_root_reason(root):
        return result("Choose a project folder", [item("bad", f"Refusing to set up {reason}",
                      "Running Git or toolkit checks on a system or top-level user folder can interfere with OS and app files.",
                      "Pick or create a dedicated project subfolder first.")])
    notes = []
    if not is_git(root):
        sh(["git", "init", "-q"], root)
        notes.append(item("good", "Started tracking this folder", "The checks need it to see what changed."))
    files = instruction_files(root)
    if files:
        sh(["git", "add", "--", *files], root)  # stage (not save) them, so the checks can watch them
    args = ["--root", str(root), "--no-prompt"] + (["--hooks"] if hooks else []) + (["--yes"] if confirmed or not files else [])
    done = tool("init.py", *args, root=root)
    if done.returncode != 0:
        return result("Setup hit a problem", notes + [item("bad", "Setup did not finish", done.stdout.strip()[-300:] or done.stderr.strip()[-300:],
                                                         "Copy this message to your AI or a friend who codes.")])
    notes.append(item("good", "Created your checklist", "It lists what gets checked every time."))
    if files and not confirmed:
        notes.append(item("warn", f"{len(files)} AI instruction file(s) are waiting for your OK: {', '.join(files)}",
                          "They tell AI tools how to behave, so you should read them once.", "Choose \"Read and approve AI rules\".", "approval"))
    elif files:
        notes.append(item("good", "Approved your AI instruction files", "From now on you are warned if they change."))
    if hooks:
        notes.append(item("good", "Added a guard that runs before each save", "A bad file can no longer be saved by accident."))
    waiting = bool(files) and not confirmed
    return result("Your project is set up", notes, next="Next: read and approve your AI rules." if waiting else "Next: check your work.", go="review" if waiting else "check")


def check(root: Path) -> dict:
    blocked = need_project(root)
    if blocked:
        return blocked
    if not (root / "gate.json").is_file():
        return result("Nothing to check yet", [item("warn", "This project has no checklist", fix="Choose \"Set up this project\" first.")], needs="setup")
    done = tool("gate.py", root=root)
    steps = re.findall(r"^- (pass|FAIL) (\S+)", done.stdout, re.MULTILINE)
    items: list[dict] = []
    for outcome, name in steps:
        if outcome == "pass":
            continue
        log = root / ".toolkit" / "logs" / f"{name}.log"
        text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
        found = explain(text)
        items += found or [item("bad", f"The \"{name}\" check failed", text.strip()[-300:] or "No details were saved.", "Copy this message to your AI.")]
    passed = [n for o, n in steps if o == "pass"]
    if not steps:
        items.append(item("warn", "No checks ran", done.stdout.strip()[-200:], "Open gate.json or run Set up again."))
    if passed and not items:
        items.append(item("good", f"All {len(passed)} checks passed", ", ".join(passed)))
    levels = {i["level"] for i in items}
    headline = "Something needs your attention" if "bad" in levels else "Almost there" if "warn" in levels else "Everything looks good"
    return result(headline, items, ai_message=ai_message(items), go=go_after("check", "bad" not in levels))


def review(root: Path, approve: bool = False) -> dict:
    blocked = need_project(root)
    if blocked:
        return blocked
    files = instruction_files(root)
    if not files:
        return result("No AI instruction files found", [item("good", "Nothing to review",
                      "These are files named AGENTS.md, CLAUDE.md or GEMINI.md. You have none yet.")], files={})
    shown = {n: (root / n).read_text(encoding="utf-8", errors="replace")[:MAX_SHOWN] for n in files if (root / n).is_file()}
    if approve:
        tool("instruction_check.py", "--update-baseline", root=root)
    done = tool("instruction_check.py", root=root)
    items = explain(done.stdout)
    for entry in items:
        if entry.get("kind") == "approval":
            entry["fix"] = "Read the files below. Approve them only if they look right."
    if done.returncode == 0:
        items = [item("good", "Your AI instruction files are approved and unchanged", "You will be warned if anyone edits them.")]
    headline = "Approved" if approve and done.returncode == 0 else "Read these, then approve them" if done.returncode else "All clear"
    return result(headline, items, files=shown, ai_message=ai_message(items), go=go_after("review", done.returncode == 0))


def ready(root: Path) -> dict:
    blocked = need_project(root)
    if blocked:
        return blocked
    base = next((b for b in ("origin/main", "origin/master", "main", "master") if sh(["git", "rev-parse", "--verify", "-q", b], root).returncode == 0), None)
    items: list[dict] = []
    tree = tool("tree_check.py", root=root)
    items += explain(tree.stdout)
    if base:
        table = tool("round_table.py", base, root=root)
        items += explain(table.stdout)
    else:
        items.append(item("warn", "Could not compare with a main version", "There is no main branch to compare against.", "This is normal for a brand-new project."))
    marker = root / ".toolkit" / "last-gate.json"
    if (root / "gate.json").is_file():
        if not marker.is_file():
            items.append(item("warn", "You have not run the checks yet", fix="Choose \"Check my work\" first."))
        elif not gate_passed(root):
            items.append(item("bad", "The last full check did not pass on this exact version, or is over an hour old",
                              fix="Choose \"Check my work\" again after your last change."))
    if not any(i["level"] != "good" for i in items):
        items = [item("good", "Safe to share", "No secrets, no risky files, and the change is a reasonable size.")]
    clear = all(i["level"] == "good" for i in items)
    return result("Safe to share" if clear else "Hold on before you share", items, ai_message=ai_message(items),
                  next="You are done. Share it with confidence." if clear else "")


def lookup_conf(root: Path) -> dict:
    try:
        return json.loads((root / ".toolkit" / "lookup.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def switch(sid: str, label: str, help_: str, on: bool, **extra: object) -> dict:
    return {"id": sid, "label": label, "help": help_, "on": on, **extra}


def settings_view(root: Path, confirmed: bool = False, name: str | None = None) -> dict:
    """Every automatic part of the toolkit as an on/off switch: the hooks for each AI tool, the lookups, and each stored tool."""
    blocked = need_project(root)
    if blocked:
        return blocked
    conf = lookup_conf(root)
    switches = [
        switch("prompt_hook", "Check my saved answers when I send a prompt",
               "Adds a short note, only when something fits. Stays silent otherwise.", conf.get("prompt_hook") is not False, group="Automatic help"),
        switch("lookup", "Check saved answers before a web search",
               "Saves each search so asking again is free.", conf.get("enabled") is not False, group="Automatic help"),
        switch("design_hook", "Point the AI at my design profile for UI work",
               "When a prompt is about design, layout or colour, adds a note naming the right project profile and wireframes.", conf.get("design_hook") is not False, group="Automatic help"),
    ]
    if (TOOLS / "researcher.py").is_file():
        switches.append(switch("research", "Search the internet for helpful tools, papers and articles",
                               "When you ask for something nothing stored can do, a few generic keywords (never your prompt, files or names) go to GitHub, arXiv and Hacker News in the "
                               "background. What it finds waits in your Wishlist as links for your approval. Every request is logged in .toolkit/research-log.jsonl. Off until you switch it on.",
                               conf.get("research") is True, group="Automatic help"))
    if (TOOLS / "gaps.py").is_file():
        switches.append(switch("propose_hint", "Ask the AI to save what it learns for next time",
                               "When nothing stored fits a task, the AI is told once per chat to propose a reusable tool, skill or technique. You approve each one.",
                               conf.get("propose_hint") is not False, group="Automatic help"))
    if (TOOLS / "enable_hooks.py").is_file():
        import enable_hooks
        for agent in enable_hooks.AGENTS:
            switches.append(switch("agent:" + agent, f"Turn the toolkit on in {enable_hooks.LABEL[agent]}",
                                   "Every new chat starts with it already working." + (" Codex asks you to trust it once (type /hooks)." if agent == "codex" else ""),
                                   enable_hooks.is_on(agent, root), group="Your AI tools"))
    if (TOOLS / "mcp_server.py").is_file() and (TOOLS / "enable_hooks.py").is_file():
        import enable_hooks
        for agent in enable_hooks.MCP_AGENTS:
            switches.append(switch("mcp:" + agent, f"Let {enable_hooks.LABEL[agent]} ask the toolkit directly",
                                   "Adds an MCP server so the AI can look things up and propose new items itself. It cannot approve, run or remove anything. "
                                   "Claude Code asks you to approve a project's MCP server once.",
                                   enable_hooks.mcp_is_on(agent, enable_hooks.find_project(root)), group="Your AI tools"))
    if (TOOLS / "library.py").is_file():
        import library
        off = library.switched_off(root)
        for entry, _, pending in library.all_entries(library.store_dir(root, None)):
            if not pending:
                switches.append(switch("tool:" + entry["name"], f"{entry['name']} ({library.kind_of(entry)})", entry["summary"], entry["name"] not in off, group="Stored tools, skills and techniques"))
    items = [item("good", "Everything here is optional", "Switch things off any time; nothing is deleted.")]
    return result("Settings", items, switches=switches)


def toggle(root: Path, sid: str, on: bool) -> dict:
    """Flip one switch. Only the fixed switches above can be changed; anything else is refused."""
    done = None
    if sid in ("prompt_hook", "lookup", "design_hook", "propose_hint", "research"):
        conf = lookup_conf(root)
        conf[{"prompt_hook": "prompt_hook", "lookup": "enabled", "design_hook": "design_hook", "propose_hint": "propose_hint", "research": "research"}[sid]] = on
        (root / ".toolkit").mkdir(exist_ok=True)
        (root / ".toolkit" / "lookup.json").write_text(json.dumps(conf, indent=2) + "\n", encoding="utf-8")
        done = True
    elif sid.startswith("agent:") and (TOOLS / "enable_hooks.py").is_file():
        import enable_hooks
        agent = sid[6:]
        if agent in enable_hooks.AGENTS:
            code, _ = enable_hooks.change(agent, enable_hooks.find_project(root), on, True)
            done = code == 0
    elif sid.startswith("mcp:") and (TOOLS / "enable_hooks.py").is_file():
        import enable_hooks
        agent = sid[4:]
        if agent in enable_hooks.MCP_AGENTS:
            code, _ = enable_hooks.mcp_change(agent, enable_hooks.find_project(root), on, True)
            done = code == 0
    elif sid.startswith("tool:") and (TOOLS / "library.py").is_file():
        import library
        name = sid[5:]
        if library.NAME_RE.match(name) and library.load(library.store_dir(root, None), name)[0]:
            library.set_enabled(root, name, on)
            done = True
    res = settings_view(root)
    if not done:
        res["items"].insert(0, item("bad", "That switch could not be changed", "Nothing was changed."))
        res["ok"], res["status"] = False, "bad"
    return res


def library_view(root: Path, confirmed: bool = False, name: str | None = None) -> dict:
    if not (Path(__file__).parent / "library.py").is_file():
        return result("Not installed here", [item("warn", "This part is not in your copy of the toolkit", "It ships with the agents profile.",
                      "Run: python3 toolkit/tools/init.py --install DEST --profile agents")])
    """The tool library in plain words: what is stored, what waits for a person, and a place to approve it."""
    import contextlib
    import io

    import library
    store = library.store_dir(root, None)
    if name and not library.NAME_RE.match(name):
        name = None  # never let a request pick a path
    if confirmed and name:
        with contextlib.redirect_stdout(io.StringIO()):
            library.cmd_approve(root, store, name, True)
    items: list[dict] = []
    files: dict[str, str] = {}
    approve_name = None
    for entry, folder, pending in library.all_entries(store):
        label = f"{entry['name']} {entry['version']}".strip()
        if pending:
            approve_name = approve_name or entry["name"]
            items.append(item("warn", f"{label} is waiting for your OK", f"{entry['summary'] or 'No description'}. Licence: {entry['licence']}. From: {entry['source']}",
                              "Read the files below, then approve it only if you trust it.", "approval"))
            items += [item("warn", note) for note in library.things_to_look_at(entry, folder)]
            for rel in entry["files"]:
                data = (folder / "files" / rel).read_bytes()
                files[f"{entry['name']}: {rel}"] = "(not a text file, so it cannot be shown)" if b"\0" in data else data.decode("utf-8", errors="replace")[:MAX_SHOWN]
        else:
            problems = library.check_files(entry, folder)
            items.append(item("bad", f"{label} no longer matches what you approved", "Its files changed. Nothing will run it.", "Remove it and add it again from a source you trust.", "approval")
                         if problems else item("good", f"{label}: {entry['summary'] or 'approved'}", "Approved and unchanged. It runs offline."))
    if not items:
        items = [item("good", "The library is empty", "It stores tools you fetched once and approved, so they run offline and cost no tokens.",
                      "To add one, ask a person to run: python3 toolkit/tools/library.py add NAME --url https://... --licence MIT")]
    waiting = sum(1 for i in items if "waiting for your OK" in i["title"])
    headline = f"{waiting} tool(s) waiting for your OK" if waiting else "Approved" if confirmed and name else "Your tool library"
    res = result(headline, items, files=files)
    if approve_name:
        res["approve"] = {"action": "library", "name": approve_name}
    return res


DAY = 86400


def health(root: Path) -> dict:
    """Is the toolkit still doing its job here? Looks for the ways protection quietly decays."""
    blocked = need_project(root)
    if blocked:
        return blocked
    items: list[dict] = []
    import time
    hook = root / ".git" / "hooks" / "pre-commit"
    if hook.is_file() and "instruction_check" in hook.read_text(encoding="utf-8", errors="replace"):
        items.append(item("good", "The save guard is installed", "Bad files are stopped before they are saved."))
    else:
        items.append(item("warn", "The save guard is not installed", "Without it, nothing stops a bad file being saved.", "Choose \"Set up this project\" again."))
    claude = root / ".claude" / "settings.json"
    if claude.is_file() and "agent_hooks" in claude.read_text(encoding="utf-8", errors="replace"):
        items.append(item("good", "Claude Code is held to your rules", "It cannot read password files or push without a passing check."))
    else:
        items.append(item("warn", "Claude Code is only asked to follow your rules, not made to",
                          "Rules in a text file are advice. A hook turns them into a rule that is enforced.",
                          "If you use Claude Code, ask a person to add the hook from templates/hooks/claude-settings.example.json."))
    if claude.is_file() and "lookup_hook" in claude.read_text(encoding="utf-8", errors="replace"):
        items.append(item("good", "Web searches check your saved answers first", "Repeat questions are answered from your own shelf and cost nothing."))
    else:
        items.append(item("warn", "Web searches do not check your saved answers first", "Every search costs tokens, even for something you already looked up.",
                          "If you use Claude Code, ask a person to add the lookup hook from templates/hooks/claude-settings.example.json."))
    try:
        info = json.loads((root / ".toolkit" / "last-gate.json").read_text(encoding="utf-8"))
        age = (time.time() - float(info.get("time", 0))) / DAY
        if not (info.get("full") and info.get("passed")):
            items.append(item("bad", "The last full check did not pass", fix="Choose \"Check my work\"."))
        elif age > 7:
            items.append(item("warn", f"You last checked {int(age)} days ago", "Problems pile up quietly between checks.", "Choose \"Check my work\"."))
        else:
            items.append(item("good", "Checked recently", "Your last full check passed."))
    except (OSError, ValueError):
        items.append(item("warn", "You have never run a full check", fix="Choose \"Check my work\"."))
    if instruction_files(root):
        ok = tool("instruction_check.py", root=root).returncode == 0
        items.append(item("good", "AI instruction files are approved and unchanged") if ok else
                     item("bad", "AI instruction files need a look", "They changed or were never approved.", "Choose \"Read and approve AI rules\".", "approval"))
    items += drift_items(root)
    ignored = sum(f.read_text(encoding="utf-8", errors="replace").count("roast-ignore")
                  for f in root.rglob("*") if f.suffix in {".css", ".js", ".ts", ".tsx", ".jsx", ".html", ".vue", ".svelte"}
                  and not {"node_modules", ".git", "dist", "build"} & set(f.parts)) if (root / "src").is_dir() else 0
    if ignored > 10:
        items.append(item("warn", f"{ignored} design warnings have been silenced", "A long ignore list usually means the check is being worked around.", "Review them and fix the ones that are not truly false alarms."))
    items += library_items(root)
    items += answer_items(root)
    items += design_items(root)
    log = root / ".toolkit" / "review-log.jsonl"
    if log.is_file():
        stats = tool("review_trigger.py", "stats", root=root).stdout.strip()
        items.append(item("warn" if "not worth" in stats else "good", "Second-AI reviews: " + stats))
    levels = {i["level"] for i in items}
    return result("Working well" if levels == {"good"} else "Needs attention" if "bad" in levels else "A few things to tidy", items)  # routine upkeep is a person's job, so no message for an AI


def library_items(root: Path) -> list[dict]:
    if not (Path(__file__).parent / "library.py").is_file():
        return []  # core-only install
    store = root / ".toolkit" / "library"
    if not store.is_dir():
        return []
    items: list[dict] = []
    waiting = [d.name for d in (store / "_pending").iterdir() if (d / "entry.json").is_file()] if (store / "_pending").is_dir() else []
    verify = tool("library.py", "verify", root=root)
    if verify.returncode != 0:
        items.append(item("bad", "A stored tool no longer matches what you approved", "Its files changed after you approved it. Nothing will run it.",
                          "Run: python3 toolkit/tools/library.py verify, then remove and re-add the tool.", "approval"))
    if waiting:
        items.append(item("warn", f"{len(waiting)} tool(s) are waiting for approval: {', '.join(waiting)}", "They cannot be used until a person reads and approves them.",
                          "Run: python3 toolkit/tools/library.py review NAME", "approval"))
    stats = tool("library.py", "stats", root=root).stdout.strip()
    m = re.match(r"(\d+) of (\d+) lookups", stats)
    if m and int(m[2]) >= 20 and int(m[1]) / int(m[2]) < 0.1:
        items.append(item("warn", "The tool library rarely has what is asked for", stats, "Add the tools you keep searching for, or stop using it."))
    elif m:
        items.append(item("good", "Tool library: " + stats))
    return items


def design_note(level: str, text: str) -> dict:
    """One design-library note in plain words: what file, what is wrong, what to do."""
    found = re.match(r"(?P<f>[^:]+):(?P<n>\d+): unverified claim: (?P<c>.*)", text, re.DOTALL)
    if found:
        name = found["f"].split("/", 2)[-1] if found["f"].count("/") > 2 else found["f"]
        claim = " ".join(found["c"].split())[:160]
        return item("warn", f"A design note in {name} (line {found['n']}) is not backed by a source",
                    f"The note says: {claim}", "Check it against where it came from, then reword it or add the source.")
    return item("bad" if level == "bad" else "warn", "Design library: " + " ".join(text.split())[:140],
                fix="Run: python3 toolkit/tools/design_library.py check")


def design_items(root: Path) -> list[dict]:
    if not (Path(__file__).parent / "design_library.py").is_file():
        return []
    import design_library
    lib = design_library.library_dir()
    if lib is None:
        return []
    problems = design_library.check(lib, root)
    items = [design_note(level, text) for level, text in problems[:6]]
    if len(problems) > 6:
        items.append(item("warn", f"{len(problems) - 6} more design library notes", fix="Run: python3 toolkit/tools/design_library.py check"))
    if not problems:
        items.append(item("good", f"Design library: {len(design_library.projects(lib))} project profiles, nothing missing or mixed up"))
    return items


def answer_items(root: Path) -> list[dict]:
    if not (Path(__file__).parent / "answer_cache.py").is_file():
        return []  # core-only install
    import answer_cache
    rows = answer_cache.load_all(answer_cache.store_dir(root))
    if not rows:
        return []
    items: list[dict] = []
    stale = [r for r in rows if answer_cache.is_stale(r)]
    unverified = [r for r in rows if not r.get("verified") and not answer_cache.is_stale(r)]
    if stale:
        items.append(item("warn", f"{len(stale)} saved answer(s) are past their time limit", "Old answers about fast-changing things can be wrong.",
                          "Remove them with: python3 toolkit/tools/answer_cache.py prune, or ask again with --fresh."))
    if unverified:
        items.append(item("warn", f"{len(unverified)} saved answer(s) have not been checked by a person", "They are used as hints, not as facts.",
                          "Open the saved answers, check the ones that matter against their sources, and mark them checked.", "approval"))
    items.append(item("good", "Saved answers: " + answer_cache.stats_text(root)))
    return items


def answers_view(root: Path, confirmed: bool = False, name: str | None = None) -> dict:
    if not (Path(__file__).parent / "answer_cache.py").is_file():
        return result("Not installed here", [item("warn", "This part is not in your copy of the toolkit", "It ships with the agents profile.",
                      "Run: python3 toolkit/tools/init.py --install DEST --profile agents")])
    """Saved answers in plain words, newest first, with a place for a person to mark one as checked."""
    import answer_cache
    store = answer_cache.store_dir(root)
    if name and not re.fullmatch(r"[0-9a-f]{16}", name):
        name = None  # never let a request pick a path
    if confirmed and name and (store / f"{name}.json").is_file():
        entry = json.loads((store / f"{name}.json").read_text(encoding="utf-8"))
        entry.update(verified=True, verified_on=time.strftime("%Y-%m-%d"))
        (store / f"{name}.json").write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")
    rows = sorted(answer_cache.load_all(store), key=lambda r: -r["saved_at"])
    items, files, target = [], {}, None
    for r in rows[:20]:
        stale = answer_cache.is_stale(r)
        level = "bad" if stale else "good" if r.get("verified") else "warn"
        items.append(item(level, r["question"][:100], answer_cache.describe(r).capitalize() + ".",
                          "Check it against its sources, then mark it checked." if level == "warn" else "", "approval" if level == "warn" else ""))
        if level == "warn" and target is None:
            target = r["id"]
            files["Answer to: " + r["question"][:60]] = render_answer(r)
    if not rows:
        items = [item("good", "No saved answers yet", "Answers from gemini_cli.py ask and research are saved here automatically, so asking again is free.")]
    res = result("Your saved answers", items, files=files, next=answer_cache.stats_text(root) if rows else "")
    if target:
        res["approve"] = {"action": "answers", "name": target}
    return res


def render_answer(row: dict) -> str:
    import answer_cache
    return answer_cache.render(row)[:MAX_SHOWN]


def drift_items(root: Path) -> list[dict]:
    """Compare the checklist with what the project has now, so new parts do not go unchecked."""
    try:
        have = {s["name"] for s in json.loads((root / "gate.json").read_text(encoding="utf-8")).get("steps", [])}
    except (OSError, ValueError):
        return []
    import init
    missing = [s["name"] for s in init.detect(root, TOOLS.as_posix()) if s["name"] not in have]
    names = {"tests": "your tests", "lint": "your code style checks", "ui": "the design checks", "secrets": "the password scan of your build"}
    return [item("warn", f"Your checklist does not cover {names.get(n, n)}", "The project grew; the checklist did not.",
                 "Run Set up again with a fresh checklist (it asks before replacing anything), or ask a person to add the step.") for n in missing]


# ---------------------------------------------------------------- design, materials, source rules, feature index

def design_view(root: Path, confirmed: bool = False, name: str | None = None) -> dict:
    """Read-only: the design library's projects, and one project's brief on request."""
    import design_library
    lib = design_library.library_dir()
    if lib is None:
        return result("No design library found", [item("warn", "There is no design-library folder next to the tools",
                      "Without it an AI has no saved taste rules or project looks to follow.", "Copy design-library/ in beside the tools folder.")])
    names = design_library.projects(lib)
    items = [item("good", f"{n}", "Open its brief to see the colours, fonts and layout rules an AI should use.", kind="design:" + n) for n in names]
    res = tool("design_library.py", "check", root=root)
    problems = [l for l in res.stdout.splitlines() if l.startswith(("BAD", "WARN"))]
    items.append(item("bad" if any(l.startswith("BAD") for l in problems) else "warn" if problems else "good",
                      "Library check: " + (f"{len(problems)} note(s)" if problems else "nothing missing or mixed up"),
                      "; ".join(l[:120] for l in problems[:3])))
    files: dict[str, str] = {}
    if name:
        if name not in names:
            return result("That project is not in the library", [item("bad", "Unknown project", "Pick one from the list.")])
        files = {f"Brief: {name}": tool("design_library.py", "brief", name, root=root).stdout[:MAX_SHOWN * 4]}
    return result("Design library", items, files=files, projects=names)


def materials_view(root: Path, confirmed: bool = False, name: str | None = None) -> dict:
    """Read-only: the ready-made surfaces, and one preset in every format on request."""
    import material_map
    presets = sorted(material_map.PRESETS)
    items = [item("good", n, "Pick it to see the numbers for three.js, glTF, Blender and CSS.", kind="material:" + n) for n in presets]
    files: dict[str, str] = {}
    swatch = ""
    if name:
        if name not in material_map.PRESETS:
            return result("That surface is not a preset", [item("bad", "Unknown preset", "Pick one from the list.")])
        spec = material_map.validate(dict(material_map.PRESETS[name]))
        swatch = str(spec.get("baseColor", ""))
        swatch = swatch if re.fullmatch(r"#[0-9A-Fa-f]{6}", swatch) else ""
        files = {fmt: material_map.FORMATS[fmt](spec) for fmt in ("three", "gltf", "blender", "css")}
    return result("Material map", items, files=files, swatch=swatch, presets=presets)


def rules_view(root: Path) -> dict:
    """Read-only: count design-rule breaks in the project's own source. Never writes a baseline."""
    folders = [d for d in ("src", "web", "app", "public", "site", "styles") if (root / d).is_dir()]
    if not folders:
        return result("No source folder to look at", [item("warn", "I looked for src, web, app, public, site and styles",
                      "None exist here, so there is nothing to check yet.", "Run it from your project folder.")])
    base = root / ".toolkit" / "design-baseline.json"
    args = [*folders, *(["--baseline", str(base)] if base.is_file() else [])]
    res = tool("design_rules.py", *args, root=root)
    counts = {l.split("\t")[0]: l.split("\t")[1] for l in res.stdout.splitlines() if len(l.split("\t")) >= 2 and l.split("\t")[0].isupper() and l.split("\t")[1].isdigit()}
    labels = {"RADIUS": "corner radii off the ladder or pill-shaped", "HARDCODED_COLOR": "colours typed in instead of using a token",
              "GRADIENT": "gradients", "EMOJI": "emoji in the interface", "MARKETING_COPY": "marketing filler words",
              "FONT": "fonts outside the project's list", "NATIVE_CHECKBOX": "plain browser checkboxes", "REDUCED_MOTION": "animation with no reduced-motion rule"}
    items = []
    for key, text in labels.items():
        n = int(counts.get(key, "0"))
        items.append(item("warn" if n else "good", f"{n} {text}" if n else f"No {text}"))
    if base.is_file() and res.returncode == 1:
        items.insert(0, item("bad", "More breaks than your saved baseline allows", "New work added findings.", "Fix the new ones; never raise the baseline to make this pass."))
    listing = tool("design_rules.py", *folders, "--list", root=root).stdout
    return result("Source design rules: " + (", ".join(folders)), items, files={"Every finding": listing[:MAX_SHOWN * 4]} if listing.strip() else {})


def wishlist_view(root: Path, confirmed: bool = False, name: str | None = None) -> dict:
    """What you keep asking for with no match, what an AI proposed and is waiting for your OK, and the honest numbers."""
    blocked = need_project(root)
    if blocked:
        return blocked
    if not (TOOLS / "gaps.py").is_file():
        return result("Not installed here", [item("warn", "This part is not in your copy of the toolkit", "It ships with the agents profile.")])
    import gaps
    import library
    import stats
    if name and re.fullmatch(r"[0-9a-f]{16}", name):
        gaps.dismiss(root, name)
    items: list[dict] = []
    files: dict[str, str] = {}
    approve_name = None
    store = library.store_dir(root, None)
    for entry, folder, pending in library.all_entries(store):
        if not pending:
            continue
        approve_name = approve_name or entry["name"]
        items.append(item("warn", f"{entry['name']} ({library.kind_of(entry)}) is waiting for your OK",
                          f"{entry['summary']}. Learned from: {entry.get('why') or 'not said'}. Proposed by: {entry.get('proposed_by') or 'a person'}.",
                          "Read it below. Approve only if it is right and safe.", "approval"))
        items += [item("warn", note) for note in library.things_to_look_at(entry, folder)]
        for rel in entry["files"]:
            data = (folder / "files" / rel).read_bytes()
            files[f"{entry['name']}: {rel}"] = "(not a text file, so it cannot be shown)" if b"\0" in data else data.decode("utf-8", errors="replace")[:MAX_SHOWN]
    for row in gaps.open_gaps(root, 8):
        items.append(item("warn", f"Asked for {row['count']} time(s), nothing stored fits: {', '.join(row['words'])}",
                          f"First asked {row['first']}, last {row.get('last', row['first'])}.",
                          "Ask an AI to research it and propose a tool, skill or technique. Or dismiss it if it was a one-off.", "gap:" + row["key"]))
    if not items:
        items.append(item("good", "Nothing is waiting and nothing is missing", "When you ask for something nothing stored can do, it shows up here."))
    items.append(item("good", "The numbers", stats.text(stats.collect(root))))
    res = result("Your wishlist", items, files=files)
    if approve_name:
        res["approve"] = {"action": "library", "name": approve_name}
    return res


def starter_view(root: Path, confirmed: bool = False, name: str | None = None) -> dict:
    """Put the starter shelf in the waiting area (nothing is approved), then show the wishlist where a person approves each one."""
    blocked = need_project(root)
    if blocked:
        return blocked
    import contextlib
    import io

    import library
    store = library.store_dir(root, None)
    with contextlib.redirect_stdout(io.StringIO()):
        library.cmd_seed(root, store)
    res = wishlist_view(root)
    res["items"].insert(0, item("good", "The starter shelf is in the waiting area", "Each skill below needs your OK before anything can use it. Read it, then approve it."))
    return res


def progress_view(root: Path) -> dict:
    """Read-only: the plan an AI wrote and the latest things the toolkit and AI did. The window polls this."""
    import activity
    data = activity.read_progress(root)
    done = sum(1 for p in data["phases"] if p["status"] == "done")
    return {"title": data["title"], "phases": data["phases"], "done": done, "recent": activity.recent(root, 40)}


def overview_view(root: Path) -> dict:
    """Read-only numbers for the window's front page cards. Every figure is a real count from your own files; savings are an estimate and say so."""
    import activity
    out = {"folder": root.name or str(root), "pending": 0, "approved": {}, "approved_total": 0, "wishes": 0, "lookups": 0, "answered_offline": 0, "tokens_estimate": 0,
           "days": activity.per_day(root, 7)}
    try:
        import stats
        s = stats.collect(root)
        approved = s["approved_items"]
        out.update(pending=s["waiting_for_approval"], approved=approved, approved_total=sum(approved.values()), wishes=s["open_wishes"], lookups=s["lookups"],
                   answered_offline=s["answered_offline"], tokens_estimate=s["tokens_saved_estimate"])
    except Exception:  # a missing part must not blank the front page
        pass
    return out


def models_view(root: Path, confirmed: bool = False, name: str | None = None) -> dict:
    """Check every .glb 3D model in the project against a phone-connection budget (reads only)."""
    blocked = need_project(root)
    if blocked:
        return blocked
    if not (TOOLS / "glb_audit.py").is_file():
        return result("Not installed here", [item("warn", "This part is not in your copy of the toolkit")])
    import activity
    import glb_audit
    rows = glb_audit.check([root])
    activity.log(root, "toolkit", f"checked {len(rows)} 3D model file(s)")
    if not rows:
        return result("No 3D models found", [item("good", "Nothing to check", "Put your .glb files in the project (for example a folder called 3d) and press this again.")])
    items = []
    for r in rows:
        rel = str(r["file"])
        try:
            rel = str(Path(r["file"]).resolve().relative_to(root.resolve()))
        except ValueError:
            pass
        if "error" in r:
            items.append(item("warn", rel, r["error"]))
        else:
            facts = f"{glb_audit.mb(r['bytes'])}, {r['triangles']:,} triangles, {r['textures']} textures, biggest {r['biggest_texture'] or 'unknown'} px"
            items.append(item(r["level"], rel, facts + ". " + " ".join(r["notes"])))
    items.append(item("good", "Together", " ".join(glb_audit.summary(rows))))
    return result("3D model check", items)


# ---- the start page: remembered projects and making a new project folder ----

PROJECT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,59}")
MAX_RECENT = 8


def recent_file() -> Path:
    """A small list of project folders you opened, kept in your own home folder (never in a project, never sent anywhere)."""
    return Path(os.environ.get("TOOLKIT_HOME") or (Path.home() / ".project-toolkit")) / "recent.json"


def recent_projects() -> list[dict]:
    try:
        rows = json.loads(recent_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for row in rows if isinstance(rows, list) else []:
        path = Path(str(row.get("path", ""))) if isinstance(row, dict) else None
        if path and path.is_dir():  # a folder that was moved or deleted just drops off the list
            out.append({"path": str(path), "name": path.name or str(path), "last": str(row.get("last", ""))[:19]})
    return out[:MAX_RECENT]


def remember_project(folder: Path) -> list[dict]:
    if not folder.is_dir():
        return recent_projects()
    path = str(folder.resolve())
    rows = [r for r in recent_projects() if r["path"] != path]
    rows.insert(0, {"path": path, "name": folder.resolve().name, "last": time.strftime("%Y-%m-%dT%H:%M:%S")})
    try:
        recent_file().parent.mkdir(parents=True, exist_ok=True)
        recent_file().write_text(json.dumps(rows[:MAX_RECENT], indent=1) + "\n", encoding="utf-8")
    except OSError:
        pass  # the list is a convenience; never block a person on it
    return rows[:MAX_RECENT]


def create_project(parent: Path, name: str) -> dict:
    """Make ONE new folder called `name` inside an existing folder, and start tracking it. Refuses odd names and anything that already exists."""
    name = name.strip()
    if not PROJECT_NAME.fullmatch(name) or name.endswith((".", " ")) or name.upper() in {"CON", "PRN", "AUX", "NUL"}:
        return {"ok": False, "error": "Use letters, numbers, spaces, dots, dashes or underscores (up to 60), starting with a letter or number."}
    if not parent.is_dir():
        return {"ok": False, "error": "The place you chose does not exist. Pick it again."}
    import init
    if reason := init.unsafe_root_reason(parent, allow_user_dir=True):
        return {"ok": False, "error": f"Cannot create a project inside {reason}. Pick your home, Desktop, Documents, or a projects folder."}
    target = parent / name
    if target.exists():
        return {"ok": False, "error": f"There is already something called {name} there. Pick another name, or use Existing project."}
    try:
        target.mkdir()
    except OSError as exc:
        return {"ok": False, "error": f"Could not make the folder: {str(exc)[:120]}"}
    sh(["git", "init", "-q"], target)
    return {"ok": True, "folder": str(target.resolve())}


FEATURES = [
    # (group, name, what it does, command or None, window action or None)
    ("Start here", "Set up this project", "Writes your checklist and installs the guard that stops bad saves.", "python3 toolkit/tools/init.py --hooks", "setup"),
    ("Start here", "Read and approve AI rules", "You read AGENTS.md and friends once, so nobody can change them behind your back.", "python3 toolkit/tools/instruction_check.py", "review"),
    ("Start here", "Check my work", "Runs every check and explains anything wrong in plain words.", "python3 toolkit/tools/gate.py", "check"),
    ("Start here", "Is it safe to share?", "Looks for passwords, risky files and very large changes.", "python3 toolkit/tools/toolkit.py ready", "ready"),
    ("Keep it working", "Health check", "Weekly: finds protection that has faded, stale tools and unchecked answers.", "python3 toolkit/tools/toolkit.py health", "health"),
    ("Keep it working", "Quick checks before a save", "Fast checks only; the guard runs these on every commit.", "python3 toolkit/tools/gate.py --fast", None),
    ("Keep it working", "Safe push", "Pushes only after the checks pass and you type yes.", "python3 toolkit/tools/safe_push.py", None),
    ("Keep it working", "Test-merge a branch", "Tries a merge without touching your work.", "python3 toolkit/tools/merge_check.py --base main", None),
    ("Keep it working", "Is a push allowed?", "Reads your ROUND-TABLE rules.", "python3 toolkit/tools/round_table.py", None),
    ("Work with AI", "Prompt-time help", "Adds a short labelled note from saved answers and stored tools when you send a prompt.", "python3 toolkit/tools/enable_hooks.py --agent all --write", "settings"),
    ("Work with AI", "Switch on Claude, Codex, Gemini", "One switch per AI tool, in Settings.", "python3 toolkit/tools/enable_hooks.py --agent codex --write", "settings"),
    ("Work with AI", "Second-AI review", "Tells you when a change is big enough that a second AI should look.", "python3 toolkit/tools/review_trigger.py check --base origin/main", None),
    ("Work with AI", "Rules vote", "Several AIs vote on shared rules; a person approves.", "python3 toolkit/tools/rules_court.py --rules AI-RULES.md --list", None),
    ("Work with AI", "One rules file for every AI", "Writes AGENTS.md, CLAUDE.md and GEMINI.md from AI-RULES.md.", "python3 toolkit/tools/house_blend.py --write", None),
    ("Work with AI", "Shared chat between AIs", "A template so several AIs keep one conversation.", "toolkit/templates/barista/SHARED-CHAT.md", None),
    ("Offline help", "Tool library", "Tools you fetched once and approved. Offline, free, switchable one by one.", "python3 toolkit/tools/library.py find \"what you need\"", "library"),
    ("Offline help", "Wishlist: what to add next", "Tasks nothing stored could help with, and tools, skills and techniques an AI proposed that wait for your OK.", "python3 toolkit/tools/gaps.py list", "wishlist"),
    ("Keep it working", "Live progress: what the AI and the toolkit are doing", "A plan with phases ticked off as an AI works, and a live feed of what the toolkit did for each prompt.", "python3 toolkit/tools/activity.py show", None),
    ("Design and looks", "Site weight check (built pages)", "Measures a built web page against a phone budget: first screen, JavaScript, hero picture, pinned sections, outside scripts, fonts, reduced motion.", "python3 toolkit/tools/site_budget.py dist", None),
    ("Keep it working", "Show a build plan as live progress", "Reads numbered stage folders (01-audit/, 02-build/ ...) and shows which stages passed.", "python3 toolkit/tools/activity.py stages path/to/build-plan", None),
    ("Design and looks", "3D model check (.glb files)", "Says in plain words whether each 3D file is light enough for a phone connection, and what to fix. Reads only.", "python3 toolkit/tools/glb_audit.py 3d", "models"),
    ("Offline help", "Starter skills (MIT)", "Ten skills: five web-design ones from Scrolltide, plus handoff, grilling, gate integrity, second look and silent failures. Added to the waiting area for your approval.", "python3 toolkit/tools/library.py seed", "starter"),
    ("Offline help", "Search the internet for what could help", "Looks at GitHub, arXiv and Hacker News with a few keywords and files links for your approval. Off until you switch it on in Settings.", "python3 toolkit/tools/researcher.py search \"your keywords\" --file", None),
    ("Offline help", "AI proposes what it learned", "After researching, an AI files a reusable skill or technique here for you to approve.", "python3 toolkit/tools/library.py propose NAME --kind technique --summary \"use when ...\" --file NOTES.md", None),
    ("Offline help", "Read a skill or technique", "Prints an approved skill or technique after checking it is unchanged.", "python3 toolkit/tools/library.py show NAME", None),
    ("Offline help", "Let the AI ask the toolkit directly (MCP)", "One switch each for Claude and Gemini; Codex has a one-line command.", "python3 toolkit/tools/enable_hooks.py --mcp --agent all --write", "settings"),
    ("Offline help", "Numbers: is it saving anything?", "Real counts, with token savings labelled as estimates.", "python3 toolkit/tools/stats.py", "wishlist"),
    ("Offline help", "Saved answers", "Answers you already paid for. Hints until a person checks them.", "python3 toolkit/tools/answer_cache.py lookup \"your question\"", "answers"),
    ("Offline help", "Settings and switches", "Turn each automatic part on or off. Nothing is deleted.", "python3 toolkit/tools/toolkit.py settings", "settings"),
    ("Design and look", "Design library", "Taste rules plus one profile per project, with wireframes.", "python3 toolkit/tools/design_library.py brief PROJECT", "design"),
    ("Design and look", "Material map", "One surface description turned into three.js, glTF, Blender and CSS.", "python3 toolkit/tools/material_map.py --preset ceramic-glaze", "materials"),
    ("Design and look", "Source design rules", "Counts radius, colour, font, emoji and motion breaks in your CSS and TS.", "python3 toolkit/tools/design_rules.py src --baseline .toolkit/design-baseline.json", "rules"),
    ("Design and look", "Find AI-looking UI", "Flags the generic look AI tools fall into.", "python3 toolkit/tools/ui_check.py src", None),
    ("Design and look", "Check the drawn page", "Opens the page in a browser; checks contrast, tap size, focus.", "node toolkit/tools/ui_render.cjs index.html --shots shots", None),
    ("Design and look", "Scan a page against the library", "Colour, font and size use against a project profile.", "python3 toolkit/tools/design_scan.py PAGE.html --project PROJECT", None),
    ("Design and look", "Find boxes inside boxes", "Lists every rectangle on a screen.", "node toolkit/tools/box_map.cjs out https://example.com --keep .btn", None),
    ("Design and look", "Audit a website's buttons", "Walks every button and link.", "electron toolkit/tools/button_map.cjs out https://example.com", None),
    ("Websites", "Site kit", "Live 3D, scroll animation, word band, float hero, lead form, Wix hand-off.", "toolkit/site-kit/README.md", None),
    ("Websites", "Find secrets before shipping", "Scans a build folder for passwords and keys.", "node toolkit/tools/secret_scan.mjs dist", None),
    ("Teams", "Shared to-do list", "Add, claim, hand off and finish tasks through GitHub.", "python3 toolkit/tools/called_it.py list", None),
    ("Teams", "What a collaborator may do", "Sets what a new person may do.", "python3 toolkit/tools/house_rules.py ask USERNAME", None),
    ("Teams", "Task batches", "Runs a list of local tasks in order.", "python3 toolkit/tools/todo_batch.py tasks.json --todo TODO.md", None),
]


GUIDE = {
    "how": [
        ("The idea", "AI tools are fast but not careful. This toolkit puts guards around them and checks their work, so mistakes and tricks are caught before anyone else sees them."),
        ("The checklist", "A short list of automatic checks (gate.json). Each one looks for one kind of problem: leaked passwords, broken files, changed AI rules, ugly or unusable pages."),
        ("The AI rules guard", "Files like AGENTS.md tell an AI how to behave. You read them once and approve them. If anything edits them later, you are told, and the AI cannot approve its own rules."),
        ("The save guard", "Before each save (commit) the quick checks run. A bad file is stopped at the door."),
        ("What it cannot do", "It cannot tell whether your idea is good, find every bug, or stop someone who turns it off. It catches common, costly mistakes. Keep a person in charge of anything you cannot undo."),
    ],
    "routine": [
        ("Once, at the start", "Set up this project. Read and approve your AI rules. Run Check my work."),
        ("Every time you work with an AI", "Before you start: open the window and look at your next step. When the AI says it is done: Check my work. Read anything it flags before you accept the work."),
        ("Before you share or publish", "Check my work, then Is it safe to share? Do not share while either says Needs attention."),
        ("When you change the AI rules on purpose", "Read and approve AI rules again. Never approve to make a warning go away."),
        ("When a check fails", "Read the plain explanation. Use Ask an AI to fix this. Run the check again. Never turn the check off to get past it."),
        ("Before you ask an AI or search", "With the lookup hook on, Claude Code does this for you before every web search and saves each result for next time. Otherwise ask your own shelf first: python3 toolkit/tools/answer_cache.py lookup \"your question\". It checks stored tools, then saved answers, offline and free. Saved answers are hints until a person checks them."),
        ("When you want a tool you do not have", "Ask the library first: python3 toolkit/tools/library.py find \"what you need\". It answers offline and costs nothing. Only if nothing fits, search, then have a person add and approve the tool."),
        ("Every week", "Run the health check. Fix anything it lists."),
        ("When the project grows", "New tests, a build folder or a website? Run Set up again so the checklist covers them. The health check will tell you."),
        ("Every month", "Look at the silenced design warnings and the second-AI review results. If a check never finds anything real, or is silenced constantly, change it instead of ignoring it."),
    ],
}
ACTIONS = {"setup": setup, "check": check, "review": review, "ready": ready, "health": health, "library": library_view, "settings": settings_view, "answers": answers_view,
           "design": design_view, "materials": materials_view, "rules": rules_view, "wishlist": wishlist_view, "starter": starter_view, "progress": progress_view, "overview": overview_view, "models": models_view}


# ---------------------------------------------------------------- terminal

def symbols(stream) -> dict[str, str]:
    try:
        "✓✗!".encode(stream.encoding or "ascii")
        return {"good": "✓", "warn": "!", "bad": "✗"}
    except (UnicodeEncodeError, LookupError):
        return {"good": "OK", "warn": "!", "bad": "X"}


def show(res: dict) -> None:
    sym = symbols(sys.stdout)
    print(f"\n{res['headline']}\n")
    for i in res["items"]:
        print(f" {sym[i['level']]} {i['title']}")
        if i["why"]:
            print(f"     Why: {i['why']}")
        if i["fix"]:
            print(f"     Do:  {i['fix']}")
    if res.get("next"):
        print(f"\n{res['next']}")
    if res.get("ai_message"):
        print("\nTo get help from an AI, paste this to it:\n----\n" + res["ai_message"] + "\n----")
    for name, text in (res.get("files") or {}).items():
        print(f"\n=== {name} ===\n{text}")


def guide() -> None:
    for heading, rows in (("HOW IT WORKS", GUIDE["how"]), ("WHAT TO DO, AND WHEN", GUIDE["routine"])):
        print(f"\n{heading}\n")
        for title, text in rows:
            print(f"  {title}\n    {text}\n")


MENU = [("setup", "Set up this project"), ("check", "Check my work"), ("review", "Read and approve AI rules"), ("ready", "Is it safe to share?"), ("health", "Keep it working (health check)"), ("guide", "How it works, and what to do when"), ("open", "Open the point-and-click window")]


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Plain-language project safety.")
    parser.add_argument("command", nargs="?", choices=[m[0] for m in MENU])
    parser.add_argument("--folder", type=Path, default=Path("."))
    parser.add_argument("--yes", action="store_true", help="I have read the AI instruction files (setup, review)")
    args = parser.parse_args(argv)
    root = args.folder.resolve()
    command = args.command
    if not command:
        print("What would you like to do?\n")
        for n, (_, label) in enumerate(MENU, 1):
            print(f"  {n}. {label}")
        try:
            pick = input("\nType a number: ").strip()
        except EOFError:
            return 0
        if not pick.isdigit() or not 1 <= int(pick) <= len(MENU):
            print("That was not one of the numbers.")
            return 1
        command = MENU[int(pick) - 1][0]
    if command == "guide":
        guide()
        return 0
    if command == "open":
        import toolkit_ui
        return toolkit_ui.serve(root)
    confirmed = args.yes
    if command in ("setup", "review") and not confirmed and instruction_files(root) and sys.stdin.isatty():
        res = review(root)
        show(res)
        confirmed = input("\nHave you read these and are they fine? Type yes to approve: ").strip().lower() == "yes"
    res = {"setup": lambda: setup(root, confirmed), "check": lambda: check(root), "ready": lambda: ready(root),
           "review": lambda: review(root, confirmed), "health": lambda: health(root)}[command]()
    show(res)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
