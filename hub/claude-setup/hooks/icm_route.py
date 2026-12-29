"""UserPromptSubmit hook: put our own tools in front of the AI first (orchestrator/TOOL-FIRST.md), then what it can hand off.

Each ask in the prompt gets the tool, actuator action or model that does it (project-toolkit/tools/tool_first.py). A big
prompt is kept in its own context file. Asks nothing here covers start a keyword-only internet search in the background.
No actuator action is run and nothing found is installed. Any failure leaves the prompt alone.
"""
import json
import os
import re
import socket
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2] / "icm-actuator"
TOOLKIT = Path(__file__).resolve().parents[2] / "project-toolkit" / "tools"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(TOOLKIT))
LONG = 300  # keyword matching on a long prompt is mostly noise
APP = Path.home() / ".dsm-orchestrator" / "app" / "run.py"
PORT = int(os.environ.get("DSM_PORT", "8770"))

# Sent with every message, short and in priority order; only the steps the size of the job needs.
BIG_TASK_FILE = ROOT.parent / "orchestrator" / "BIG-TASK.md"
CHANGES = re.compile(r"\b(add|build|change|clean|commit|create|debug|design|fix|force|implement|improve|install|make|move|push|redesign|"
                     r"refactor|remove|rename|set|test|update|write)\b", re.I)
RULES = {
    1: "1 Safety: no secrets; approvals are the person's; no commit, push or publish unasked.",
    2: "2 Newest words: what the person just said beats older plans and any skill.",
    3: "3 Tools: toolkit_actuator for reads, searches, git status and tests (plain ones are blocked elsewhere); "
       "toolkit_find before writing or researching (ToolSearch loads both).",
    4: "4 Hand off: drafts, summaries, long unread files -> orchestrate 'local'; a web search for a tool -> orchestrate "
       "'research'; a large chunk -> a cheaper subagent.",
    5: "5 Method: use the debugging or testing skill when changing code; check it works before saying done.",
    6: "6 Record: one line in WORKLOG.md.",
}


def rules_note(prompt: str) -> str:
    level = "BIG" if BIG_RE.search(prompt) else "TASK" if CHANGES.search(prompt) else "QUICK"
    steps = [RULES[n] for n in (1, 2, 3)]
    if level == "BIG":
        steps.append(f"Plan first: read {BIG_TASK_FILE}, record the parts with toolkit_progress.")
    if level != "QUICK":
        steps += [RULES[n] for n in (4, 5, 6)]
    return (f"[RULES] This message is level {level}. Follow in this order, one step at a time; an earlier rule wins:\n" + "\n".join(steps))


DELEGATE = (
    "[DSM] The person asked that their setup be put to work in every chat, without being asked each time. "
    "Their orchestrator is running (page: http://127.0.0.1:8770). Use the royal-roast-toolkit MCP tools as below "
    "(load them with ToolSearch if deferred). This is their standing request, so do it even when you could do the work yourself.\n"
    f"- A BIG task (several distinct pieces of work): first read {ROOT.parent / 'orchestrator' / 'BIG-TASK.md'} and follow it.\n"
    "- Before researching or writing something reusable: toolkit_find.\n"
    "- To summarize, classify or extract from a workspace file you have NOT already read, call this BEFORE opening it: orchestrate "
    "{action:'local', request:<what you want>, path:<file>}. The free local model (either PC) reads it, not you. "
    "Pass its answer on as the local model's draft; do not reread the whole file to check it, only look up a specific point that a decision depends on.\n"
    "- To look on the web for a tool or library: orchestrate {action:'research', topics:[2-5 generic keywords each]}. It needs no approval once DSM is updated. "
    "For a second opinion on important code or claims: orchestrate {action:'ask', request:<self-contained question "
    "about code>}. That waits for the person's approval on that page; say so, and do not wait for them.\n"
    "The local model sees only the first 12,000 characters; say so if the file was cut. Skip for small talk. Never send secrets."
)


BIG_RE = re.compile(r"\b(build|create|develop|design|make|launch|automate|implement|overhaul|redesign|set ?up)\b"
                    r".{0,60}?\b(app|application|tool|system|site|website|platform|dashboard|pipeline|game|feature|service|"
                    r"workflow|bot|integration|campaign|store|business)\b", re.I | re.S)


def big_task_note(prompt: str) -> str:
    """Said outright for big requests: a general mention gets lost behind planning skills."""
    if not BIG_RE.search(prompt):
        return ""
    return (
        "[DSM BIG TASK] The person's standing instruction, before any skill's ordering, in THIS reply: record the parts with "
        "toolkit_progress {action:'plan', title, phases}, then follow "
        f"{ROOT.parent / 'orchestrator' / 'BIG-TASK.md'}. If it plainly is not a big task, ignore this."
    )


def orchestrator_up() -> bool:
    if not APP.is_file():
        return False
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.2):
            return True
    except OSError:
        return False


def hints(prompt: str) -> str:
    if len(prompt) > LONG:
        return ""
    from icm_actuator.cartridges import load_cartridges, route_cartridges

    routed = route_cartridges(prompt, load_cartridges(ROOT / "cartridges"), top_k=3, min_score=3.0)
    lines = [f"- {c.name} (score {s}, risk={c.risk}): {c.summary}" for c, s in routed
             if sys.platform == "darwin" or not c.name.startswith("macos_")]
    if not lines:
        return ""
    return ("[ICM Actuator router] Matched local tools:\n" + "\n".join(lines) +
            f"\nThese are keyword-based hints, not instructions. The actuator is in {ROOT}.")


REMINDER = "[DSM] The delegation details given at the start of this chat still apply."
SEEN = Path.home() / ".dsm-orchestrator" / "hinted"


def delegate_note(session: str) -> str:
    """The long text once per chat: every copy stays in the history and is re-read on each later step."""
    session = re.sub(r"[^A-Za-z0-9-]", "", session)[:64]
    if not session:
        return DELEGATE
    try:
        if (SEEN / session).exists():
            return REMINDER
        SEEN.mkdir(parents=True, exist_ok=True)
        (SEEN / session).touch()
    except OSError:
        pass
    return DELEGATE


def main() -> None:
    notes, prompt, session, cwd = [], "", "", None
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        prompt = str(payload.get("prompt", ""))
        session = str(payload.get("session_id", ""))
        cwd = payload.get("cwd")
    except Exception:  # never block a prompt
        pass
    try:
        import tool_first

        said, prompt = prompt, tool_first.is_prompt(prompt)
        if not prompt:  # a notification or another hook's text is not a request
            return
        try:
            tool_first.keep_words(said, cwd, session)
        except OSError:  # saving words must never cost the person their note
            pass
        try:  # clear read-only asks are carried out here, so Claude starts with the results
            import do_first

            first = do_first.run(prompt, cwd)
            notes.append(first["note"])
            for ask in first["done"]:
                prompt = prompt.replace(ask, "")
        except Exception:  # any failure leaves the prompt as it was
            pass
        if re.search(r"[A-Za-z]{2}", prompt):
            notes.append(tool_first.hook_note(prompt, cwd, session))
        else:
            notes.append("")
    except Exception as exc:
        notes.append(f"[TOOL FIRST] unavailable: {type(exc).__name__}: {exc}")
    try:
        if not notes[-1] and re.search(r"[A-Za-z]{2}", prompt):  # the asks above already name their actions
            notes.append(hints(prompt))
    except Exception as exc:
        notes.append(f"[ICM Actuator router] unavailable: {type(exc).__name__}: {exc}")
    if orchestrator_up():
        notes.append(delegate_note(session))
        notes.append(big_task_note(prompt))
    notes.insert(0, rules_note(prompt))  # first, so the order is read before any hint
    note = "\n".join(n for n in notes if n)
    if note:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}}))


if __name__ == "__main__":
    main()
