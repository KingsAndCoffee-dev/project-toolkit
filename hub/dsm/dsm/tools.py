"""The toolkit's tools, for the dashboard and the local chat (project-toolkit/tools/toolbox.py does the work)."""
import os
import sys
from pathlib import Path


def _box():
    folder = Path(os.environ.get("DSM_ROOT") or Path.home() / "Documents" / "DSM Agentic Code") / "project-toolkit" / "tools"
    if not (folder / "toolbox.py").is_file():
        raise ValueError("The toolkit folder is not on this computer.")
    if str(folder) not in sys.path:
        sys.path.append(str(folder))
    import toolbox

    return toolbox


ANY_COMMAND = {"msi_run.py"}  # runs whatever command it is given, so it is never one click away from a small model


def _usage(tool: dict) -> str:
    """The line in the tool's own notes that shows what to type after its name."""
    try:
        head = Path(tool["path"]).read_text(encoding="utf-8", errors="replace")[:2000]
    except OSError:
        return ""
    lines = (line.strip() for line in head.splitlines())
    return next((line.split(tool["name"], 1)[1].strip()[:120] for line in lines if line.startswith("py") and tool["name"] in line), "")


def fits(ask: str) -> list:
    try:
        return [{**{k: t[k] for k in ("name", "use_when", "changes")}, "usage": _usage(t), "ask_claude": t["name"] in ANY_COMMAND}
                for t in _box().find(ask, 4)]
    except Exception:  # no toolkit must never stop the chat
        return []


def listing() -> dict:
    box = _box()
    missed = [{k: r[k] for k in ("id", "what", "why", "times")} for r in box.not_made()[:100]]  # the code itself stays on disk
    return {"auto": sorted(box.auto_tools(), key=lambda t: str(t.get("made", "")), reverse=True), "not_made": missed,
            "total": len(box.tools())}


def run(name: str, args: str, changes: bool = False) -> dict:
    """`changes` is the person's yes, given on a button that says the tool can change things."""
    if Path(str(name)).stem + ".py" in ANY_COMMAND:
        raise ValueError("That tool runs any command. Ask a Claude chat to run it.")
    code, out = _box().run(str(name), str(args or ""), cwd=Path.home(), changes=changes, timeout=120)
    return {"ok": code == 0, "output": out[-20_000:]}


def decide(ident: str, choice: str) -> dict:
    if choice not in ("make", "dismiss", "remove"):
        raise ValueError("Unknown choice.")
    return {"done": _box().decide(str(ident), choice)}
