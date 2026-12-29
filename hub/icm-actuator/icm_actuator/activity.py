"""One small file per run, so the DSM dashboard's Live view can show work that is not a queued job.

Writing must never break the work itself, so every file error is ignored.
"""
import json
import os
import time
from pathlib import Path
from typing import Optional

from .safety import redact_secrets

KEEP = 100


def folder() -> Path:
    return Path(os.environ.get("DSM_HOME") or Path.home() / ".dsm-orchestrator") / "activity"


def _write(path: Path, entry: dict) -> None:
    part = path.with_suffix(".part")
    part.write_text(json.dumps(entry), encoding="utf-8")
    os.replace(part, path)  # the dashboard never reads half a file


def start(title: str, cap: str = "actuator") -> Optional[Path]:
    try:
        folder().mkdir(parents=True, exist_ok=True)
        for old in sorted(folder().glob("*.json"))[:-KEEP]:
            old.unlink(missing_ok=True)
        path = folder() / f"{time.time_ns()}-{os.getpid()}.json"
        _write(path, {"title": redact_secrets(title)[:200], "cap": cap, "state": "running", "at": time.time()})
        return path
    except OSError:
        return None


def finish(path: Optional[Path], ok: bool, detail: str = "") -> None:
    if not path:
        return
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))
        entry.update(state="done" if ok else "failed", ended=time.time(), detail=redact_secrets(detail)[-400:])
        _write(path, entry)
    except (OSError, ValueError):
        pass


def chat_started(session: str, prompt: str) -> None:
    """A Claude chat began working. Its Stop hook calls chat_ended."""
    chat_ended(session)  # one row per chat: a new prompt closes the one before
    if prompt.lstrip().startswith("<"):  # the app's own notes, not something the person typed
        prompt = "carrying on after a background task"
    path = start(f"Claude: {prompt}", "llm.claude")
    if path and session:
        try:
            os.replace(path, path.with_name(f"{path.stem}-{session[:8]}.json"))
        except OSError:
            pass


def chat_ended(session: str) -> None:
    if session:
        for path in folder().glob(f"*-{session[:8]}.json"):
            try:
                running = json.loads(path.read_text(encoding="utf-8")).get("state") == "running"
            except (OSError, ValueError):
                continue
            if running:
                finish(path, True)
