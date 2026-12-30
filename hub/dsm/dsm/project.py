"""One project's Log, Usage and Preview.

The preview is its own small server on a random loopback port: another origin from the dashboard, GET only, plain files
of one project folder, never dot-files or secret-looking ones. Its pages run in a sandbox with no origin of their own.
Nothing of the project is ever started here.
"""
from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import quote, unquote, urlsplit

LOG_BYTES = 600_000  # per project; the older half goes when it is reached
_LOCK = threading.Lock()

_SECRETS = [(re.compile(p, re.I | re.S), to) for p, to in (
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|$)", "[hidden key]"),
    (r"\b(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|xox[abprs]-[A-Za-z0-9-]+"
     r"|AIza[0-9A-Za-z_-]{30,}|eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]+)", "[hidden]"),
    (r"(bearer|basic)\s+[A-Za-z0-9._~+/=-]{6,}", r"\1 [hidden]"),
    (r"((?:password|passwd|token|secret|api[_-]?key|authorization)[\"']?\s*[=:]\s*[\"']?)(?!bearer|basic)[^\s\"'&;]+", r"\1[hidden]"),
    (r"(://[^/\s:@]+:)[^/\s@]+@", r"\1[hidden]@"))]


def clean(text: str) -> str:
    for pattern, to in _SECRETS:
        text = pattern.sub(to, text)
    return text


# --- log -----------------------------------------------------------------------

def _log(home: Path, name: str) -> Path:
    return home / "leads" / f"{hashlib.sha256(name.encode()).hexdigest()[:20]}.log"


def note(home: Path, name: str, who: str, what: str, text: str) -> None:
    """One line of the timeline. Never raises: a log must not stop the work."""
    line = json.dumps({"at": time.time(), "who": who, "what": what, "text": clean(str(text))[:1500]}) + "\n"
    try:
        with _LOCK:
            path = _log(home, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as out:
                out.write(line)
            if path.stat().st_size > LOG_BYTES:
                kept = path.read_bytes()[-LOG_BYTES // 2:]
                path.write_bytes(kept[kept.find(b"\n") + 1:])
    except OSError:
        pass


def renamed(home: Path, old: str, new: str) -> None:
    try:
        os.replace(_log(home, old), _log(home, new))
    except OSError:
        pass


def log(home: Path, name: str) -> List[Dict[str, Any]]:
    try:
        lines = _log(home, name).read_text(encoding="utf-8", errors="replace").splitlines()[-600:]
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


# --- usage -----------------------------------------------------------------------

def usage(home: Path, name: str, was: tuple = ()) -> Dict[str, Any]:
    from . import spend

    turns = [t for t in spend.turns(home) if t["name"] in (name, *was)]
    totals: Dict[tuple, Dict[str, Any]] = {}
    for turn in turns:
        key = (turn["who"], turn.get("model") or "model not reported")
        row = totals.setdefault(key, {"who": key[0], "model": key[1], "turns": 0, "tokens": 0, "unknown": 0})
        row["turns"] += 1
        row["tokens"] += turn["tokens"] or 0
        row["unknown"] += turn["tokens"] is None
    for row in totals.values():
        row["how"] = "unknown" if row["unknown"] == row["turns"] else "measured"
    plan = [r for r in spend.view(home, _NoJobs())["rows"] if "plan left" in r["label"] or r["label"].split(": ")[-1] in
            spend.SHORT.values() or "%" in r["value"]]
    return {"turns": turns[:100], "totals": list(totals.values()), "plan": plan}


class _NoJobs:
    def recent(self, limit: int) -> list:
        return []


# --- preview ----------------------------------------------------------------------

PICTURES = (".png", ".jpg", ".jpeg")
_SKIP = {"node_modules", "__pycache__"}
_HIDDEN = re.compile(r"(^\.|^id_(rsa|ed25519|ecdsa)|credential|^secrets?(\.|$)|^token(\.|$)|\.(pem|key|pfx|p12|db|sqlite)$)", re.I)
_KEYS: Dict[str, Path] = {}  # unguessable part of the address -> project folder
_SERVER: Optional[ThreadingHTTPServer] = None
DASHBOARD = [8770]


def allowed(folder: Path, relative: str) -> Optional[Path]:
    """The file to serve, or None. Judged on the name asked for and again on where it really is."""
    if not relative or "\\" in relative or ":" in relative or "\0" in relative:
        return None
    try:
        path = (folder / relative).resolve()
        inside = path.relative_to(folder.resolve()).parts
    except (OSError, ValueError):
        return None
    for part in [*relative.split("/"), *inside]:
        if part in ("", ".", "..") or part in _SKIP or _HIDDEN.search(part) or part != part.rstrip(" ."):
            return None
    return path if path.is_file() else None


class _Files(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        port = self.server.server_address[1]
        parts = unquote(urlsplit(self.path).path).lstrip("/").split("/", 1)
        folder = _KEYS.get(parts[0])
        path = None
        if self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}") and folder and len(parts) == 2:
            path = allowed(folder, parts[1])
        if path is None or path.stat().st_size > 20_000_000:
            return self.send_error(404)
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        frames = " ".join(f"http://{host}:{DASHBOARD[0]}" for host in ("127.0.0.1", "localhost"))
        self.send_header("Content-Security-Policy", "sandbox allow-scripts; default-src 'self' data: blob: 'unsafe-inline' "
                         f"'unsafe-eval'; form-action 'none'; frame-ancestors {frames}")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args) -> None:
        pass


def _address(folder: Path) -> str:
    """http://127.0.0.1:<port>/<key> for this folder, starting the file server the first time."""
    global _SERVER
    with _LOCK:
        if _SERVER is None:
            _SERVER = ThreadingHTTPServer(("127.0.0.1", 0), _Files)
            _SERVER.daemon_threads = True
            threading.Thread(target=_SERVER.serve_forever, daemon=True).start()
        key = next((k for k, v in _KEYS.items() if v == folder), None)
        if key is None:
            key = secrets.token_urlsafe(18)
            _KEYS[key] = folder
    return f"http://127.0.0.1:{_SERVER.server_address[1]}/{key}"


def preview(folder: Optional[Path], messages: List[dict]) -> Dict[str, Any]:
    links: List[str] = []
    for message in reversed(messages):
        for found in re.findall(r"http://(?:localhost|127\.0\.0\.1)(?::\d{2,5})?(?:/[A-Za-z0-9._~/?=&%-]*)?(?![A-Za-z0-9.:@-])",
                                message.get("text", "") if message.get("who") == "lead" else ""):
            port = urlsplit(found).port
            if port not in (DASHBOARD[0], 8770) and found.rstrip(".") not in links:
                links.append(found.rstrip("."))
    if folder is None:
        return {"page": "", "pictures": [], "links": links[:5]}
    base = _address(folder.resolve())
    pictures, pages = [], []
    for place, folders, names in os.walk(folder):
        folders[:] = [f for f in folders if f not in _SKIP and not f.startswith(".")]
        for name in names:
            relative = (Path(place) / name).relative_to(folder).as_posix()
            kind = name.lower().rsplit(".", 1)[-1]
            if "." + kind in PICTURES and allowed(folder, relative):
                pictures.append((os.path.getmtime(Path(place) / name), relative))
            elif kind == "html" and allowed(folder, relative):
                pages.append(relative)
        if len(pictures) + len(pages) > 2000:
            break
    pages.sort(key=lambda p: (p.rsplit("/", 1)[-1] != "index.html", p.count("/"), p))
    return {"page": f"{base}/{quote(pages[0])}" if pages else "", "links": links[:5],
            "pictures": [{"name": n, "url": f"{base}/{quote(n)}"} for _, n in sorted(pictures, reverse=True)[:40]]}


def view(name: Any, tab: str, root: Path, home: Path) -> Dict[str, Any]:
    """What the page asks for. The caller has checked it is our own page."""
    from . import lead, wizard

    record = lead._load(home, name)
    if record is None:
        raise ValueError("There is no chat for that project yet.")
    if tab == "log":
        return {"rows": log(home, record["name"])}
    if tab == "usage":
        return usage(home, record["name"], tuple(record.get("was") or ()))
    if tab == "preview":
        folder = wizard._folders(root).get(record["name"]) if record["existing"] or record["go"] else None
        return preview(folder, record["messages"])
    raise ValueError("unknown view")
