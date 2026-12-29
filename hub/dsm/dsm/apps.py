"""The other local pages, shown as tabs inside the DSM page so there is one thing to open.

Toolkit: started here, on a random port behind its own secret link, exactly as its own window does it.
PCs: the two-PC control deck, which already runs on its own at sign-in.
"""
from __future__ import annotations

import contextlib
import io
import socket
import sys
import threading
from pathlib import Path
from typing import Optional, Tuple

DECK_PORT = 8765
_lock = threading.Lock()


def toolkit(root: Path, body: dict) -> Tuple[int, dict]:
    """One action of the Toolkit screen, run by the toolkit's own code inside the dashboard."""
    tools = root / "project-toolkit" / "tools"
    if not (tools / "toolkit_ui.py").is_file():
        raise ValueError("The toolkit was not found in the workspace folder")
    if str(tools) not in sys.path:
        sys.path.insert(0, str(tools))
    import toolkit_ui

    name = str(body.get("name", ""))
    args = dict(body.get("args") or {})
    args.setdefault("folder", str(root))
    return toolkit_ui.call(name, args, str(root))


def _library(root: Path):
    tools = str(root / "project-toolkit" / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import library

    return library


def shelf_flags(root: Path) -> dict:
    """For each waiting item, the things the toolkit says to look at before trusting it."""
    try:
        library = _library(root)
        return {entry["name"]: sorted({note.rsplit(": ", 1)[-1] for note in library.things_to_look_at(entry, folder)})
                for entry, folder, pending in library.all_entries(library.store_dir(root, None)) if pending}
    except (ImportError, OSError, ValueError, KeyError):
        return {}


def approve(root: Path, names) -> dict:
    """The person pressed Approve on the page. Only the names that were shown to them are approved."""
    if not isinstance(names, list) or not names:
        raise ValueError("nothing to approve")
    library = _library(root)
    store = library.store_dir(root, None)
    done, failed = [], []
    for name in names:
        if not isinstance(name, str) or not library.NAME_RE.match(name):
            raise ValueError("not a shelf item name")
        said = io.StringIO()
        with _lock, contextlib.redirect_stdout(said):
            code = library.cmd_approve(root, store, name, True)
        if code == 0:
            done.append(name)
        else:
            failed.append(f"{name}: {(said.getvalue().strip().splitlines() or ['failed'])[-1]}")
    return {"approved": done, "failed": failed}


def deck_url() -> str:
    try:
        socket.create_connection(("127.0.0.1", DECK_PORT), timeout=1).close()
    except OSError:
        raise ValueError("The two-PC control deck is not running on this computer") from None
    return f"http://127.0.0.1:{DECK_PORT}/"
