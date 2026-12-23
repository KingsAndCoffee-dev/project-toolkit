#!/usr/bin/env python3
"""TOOLKIT WINDOW: a point-and-click page for people who do not use a terminal.

CONTACTS: nothing leaves your computer. It listens on 127.0.0.1 only (a random port, behind a secret link) and opens
that link in your own browser. Only the four fixed actions in toolkit.py can run; nothing else can be requested.

    python3 toolkit_ui.py [--folder PATH] [--no-browser]

Stdlib only.
"""

from __future__ import annotations

import argparse
import html
import json
import secrets
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings  # noqa: E402
import toolkit  # noqa: E402

PAGE = (Path(__file__).resolve().parent / "toolkit_ui.html")


class Handler(BaseHTTPRequestHandler):
    token = ""
    port = 0
    default_folder = "."
    server_version = "Toolkit"
    frame_ancestors = "'none'"  # DSM narrows this to its own page so it can show the window as a tab

    def log_message(self, *args: object) -> None:  # keep the terminal quiet
        pass

    def allowed_host(self) -> bool:
        # Refuses requests that reach us through another name (DNS rebinding) or from another web page.
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        return host in (f"127.0.0.1:{self.port}", f"localhost:{self.port}") and (origin is None or origin in (f"http://127.0.0.1:{self.port}", f"http://localhost:{self.port}"))

    def send(self, code: int, body: bytes, kind: str = "application/json") -> None:
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors " + self.frame_ancestors)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        tok = query.get("t", [""])[0]
        if not self.allowed_host() or not secrets.compare_digest(tok, self.token):
            return self.send(403, b"This link is not valid. Close this tab and start the toolkit again.", "text/plain")
        if parsed.path == "/":
            page = PAGE.read_text(encoding="utf-8").replace("__TOKEN__", self.token).replace("__FOLDER__", html.escape(self.default_folder, quote=True))
            return self.send(200, page.encode("utf-8"), "text/html")
        if parsed.path == "/manifest.webmanifest":
            manifest = {
                "name": "Project Toolkit",
                "short_name": "Toolkit",
                "start_url": f"/?t={self.token}",
                "display": "standalone",
                "background_color": "#DFE3D6",
                "theme_color": "#DFE3D6",
                "icons": [{"src": f"/icon.svg?t={self.token}", "sizes": "any", "type": "image/svg+xml"}],
            }
            return self.send(200, json.dumps(manifest).encode("utf-8"), "application/manifest+json")
        if parsed.path == "/icon.svg":
            svg = (
                b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
                b'<rect width="64" height="64" rx="12" fill="#14171A"/>'
                b'<rect x="10" y="10" width="44" height="44" rx="6" fill="#EAF5A6"/>'
                b'<path d="M22 24h20v6H35v16h-6V30h-7z" fill="#14171A"/></svg>'
            )
            return self.send(200, svg, "image/svg+xml")
        return self.send(403, b"This link is not valid. Close this tab and start the toolkit again.", "text/plain")

    def do_POST(self) -> None:
        if not self.allowed_host() or not secrets.compare_digest(self.headers.get("X-Token", ""), self.token):
            return self.send(403, b'{"error":"not allowed"}')
        name = urlparse(self.path).path.removeprefix("/api/")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(min(size, 10_000)) or b"{}")
        except ValueError:
            return self.send(400, b'{"error":"bad request"}')
        if name == "prefs":
            return self.send(200, json.dumps({"values": settings.load_settings(), "choices": settings.CHOICES}).encode())
        if name == "prefs_set":
            try:
                updated = settings.set_value(str(body.get("key", "")), body.get("value"))
                return self.send(200, json.dumps({"ok": True, "values": updated}).encode())
            except (KeyError, ValueError) as exc:
                return self.send(400, json.dumps({"ok": False, "error": str(exc)}).encode())
        if name == "guide":
            return self.send(200, json.dumps(toolkit.GUIDE).encode())
        if name == "features":
            keys = ("group", "name", "what", "command", "action")
            return self.send(200, json.dumps({"features": [dict(zip(keys, row)) for row in toolkit.FEATURES]}).encode())
        if name == "recent":
            return self.send(200, json.dumps({"recent": toolkit.recent_projects(), "home": str(Path.home()), "here": self.default_folder}).encode())
        if name == "remember":
            return self.send(200, json.dumps({"recent": toolkit.remember_project(Path(str(body.get("folder", ""))).expanduser())}).encode())
        if name == "newproject":
            return self.send(200, json.dumps(toolkit.create_project(Path(str(body.get("parent", ""))).expanduser(), str(body.get("name", "")))).encode())
        if name == "pick":
            return self.send(200, json.dumps({"folder": pick_folder()}).encode())
        root = Path(str(body.get("folder", "."))).expanduser()
        if name == "status":
            return self.send(200, json.dumps(toolkit.status(root)).encode())
        if name not in toolkit.ACTIONS and name != "toggle":
            return self.send(404, b'{"error":"unknown action"}')
        if name == "toggle":
            try:
                res = toolkit.toggle(root, str(body.get("id", "")), body.get("on") is True)
            except Exception as exc:
                res = toolkit.result("Something went wrong", [toolkit.item("bad", "The toolkit hit an unexpected problem", str(exc)[:300])])
            return self.send(200, json.dumps(res).encode())
        confirmed = body.get("confirmed") is True
        action = toolkit.ACTIONS[name]
        try:
            tool_name = str(body.get("name", "")) or None
            res = (action(root, confirmed, tool_name) if name in ("library", "answers", "design", "materials", "wishlist", "starter", "models") else
                   action(root, confirmed) if name in ("setup", "review") else action(root))
        except Exception as exc:  # show a person something readable, never a stack trace
            res = toolkit.result("Something went wrong", [toolkit.item("bad", "The toolkit hit an unexpected problem", str(exc)[:300],
                                                                       "Copy this message to your AI or a friend who codes.")])
        self.send(200, json.dumps(res).encode())


def pick_folder() -> str:
    """Native folder chooser on the machine running the window; empty when none is available."""
    try:
        if sys.platform == "darwin":
            out = subprocess.run(
                ["osascript", "-e", 'POSIX path of (choose folder with prompt "Choose your project folder")'],
                capture_output=True, text=True, timeout=300,
            )
            return out.stdout.strip().rstrip("/") if out.returncode == 0 else ""
        import tkinter
        from tkinter import filedialog
        window = tkinter.Tk()
        window.withdraw()
        window.attributes("-topmost", True)
        chosen = filedialog.askdirectory(title="Choose your project folder")
        window.destroy()
        return chosen or ""
    except Exception:
        return ""


def make_server(folder: str) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Handler.token, Handler.port, Handler.default_folder = secrets.token_urlsafe(24), server.server_address[1], folder
    return server


def serve(folder: Path, open_browser: bool = True) -> int:
    import init
    safe_default = "" if init.unsafe_root_reason(folder) else str(folder)
    server = make_server(safe_default)
    url = f"http://127.0.0.1:{Handler.port}/?t={Handler.token}"
    print(f"The toolkit window is at:\n  {url}\nLeave this window open while you use it. Press Ctrl+C to stop.")
    if open_browser:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", type=Path, default=Path("."))
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    return serve(args.folder.resolve(), not args.no_browser)


if __name__ == "__main__":
    raise SystemExit(main())
