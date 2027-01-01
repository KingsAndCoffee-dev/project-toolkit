#!/usr/bin/env python3
"""WEB CHECKS: run the web checkers on a site folder or URL, and serve as a Claude Code Stop hook.

    python3 tools/web_checks.py FOLDER|URL          quick: design, secrets, drawn page, links
    python3 tools/web_checks.py FOLDER|URL --full   also Lighthouse, accessibility, Renderlint
    python3 tools/web_checks.py --hook              quick checks when the site changed this turn

CONTACTS: serves a folder on 127.0.0.1 only; the checkers it starts open the page or URL you name and its links.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
WEB = {".html", ".css", ".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte"}
SKIP = {"node_modules", ".git", ".toolkit", "graphify-out"}


def env() -> dict:
    out = dict(os.environ, PYTHONUTF8="1")
    out["PATH"] = out.get("PATH", "").replace('"', "")  # one stray quote hides node from the .cmd launchers
    if os.name == "nt":
        out["NODE_PATH"] = str(Path(out.get("APPDATA", "")) / "npm" / "node_modules")
    return out


def site_root(folder: Path) -> Path | None:
    for sub in ("", "public", "site", "dist"):
        if (folder / sub / "index.html").is_file():
            return folder / sub
    return None


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address) -> None:
        pass  # a checker closing its connection early is not a finding


def run(target: str, full: bool) -> list[tuple[str, bool, str]]:
    server = None
    url, cwd, source = target, Path.cwd(), None
    if not target.startswith(("http://", "https://")):
        cwd = Path(target).resolve()
        source = site_root(cwd)
        if source is None:
            raise SystemExit(f"No index.html in {cwd}, public/, site/ or dist/.")
        server = Server(("127.0.0.1", 0), functools.partial(Quiet, directory=str(source)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_address[1]}/"
    node = shutil.which("node") or "node"
    steps = [("drawn page", [node, str(TOOLS / "ui_render.cjs"), url]),
             ("links", [sys.executable, str(TOOLS / "linkinator_check.py"), url])]
    if source:
        steps = [("design", [sys.executable, str(TOOLS / "ui_check.py"), str(source)]),
                 ("secrets", [node, str(TOOLS / "secret_scan.mjs"), str(source)])] + steps
    if full:
        steps += [("lighthouse", [sys.executable, str(TOOLS / "lighthouse_ci.py"), url]),
                  ("accessibility", [sys.executable, str(TOOLS / "equal_access.py"), url]),
                  ("renderlint", [sys.executable, str(TOOLS / "renderlint.py"), url])]
    results = []
    try:
        for name, command in steps:
            try:
                done = subprocess.run(command, cwd=cwd, env=env(), stdin=subprocess.DEVNULL, capture_output=True,
                                      text=True, encoding="utf-8", errors="replace", timeout=240)
                results.append((name, done.returncode == 0, (done.stdout + done.stderr).strip()))
            except subprocess.TimeoutExpired:
                results.append((name, False, "timed out after 240 s"))
    finally:
        if server:
            server.shutdown()
    return results


def report(results: list[tuple[str, bool, str]]) -> str:
    lines = []
    for name, passed, output in results:
        lines.append(f"- {'pass' if passed else 'FAIL'} {name}")
        if not passed:
            lines += [f"    {line[:160]}" for line in output.splitlines()[-6:]]
    return "\n".join(lines)


def fingerprint(folder: Path) -> str:
    digest, count = hashlib.sha256(), 0
    for base, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in SKIP)
        for name in sorted(files):
            if Path(name).suffix.lower() in WEB:
                stat = os.stat(os.path.join(base, name))
                digest.update(f"{base}/{name}:{stat.st_mtime_ns}:{stat.st_size}".encode())
                count += 1
        if count > 3000:
            break
    return digest.hexdigest()


def hook() -> int:
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    folder = Path(event.get("cwd") or ".")
    if event.get("stop_hook_active") or site_root(folder) is None:
        return 0
    state = folder / ".toolkit" / "web_checks.txt"
    now = fingerprint(folder)
    before = state.read_text(encoding="utf-8") if state.is_file() else ""
    state.parent.mkdir(exist_ok=True)
    state.write_text(now, encoding="utf-8")
    if not before or before == now:  # first sight of a project only records it
        return 0
    results = run(str(folder), full=False)
    if not all(passed for _, passed, _ in results):
        print(json.dumps({"decision": "block", "reason": "Web checks on the files just changed:\n" + report(results)
                          + "\nFix what this change caused; say what was already there."}))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("target", nargs="?", help="site folder or http(s) URL")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--hook", action="store_true")
    args = parser.parse_args(argv)
    if args.hook:
        return hook()
    if not args.target:
        parser.error("give a folder or URL")
    results = run(args.target, args.full)
    print(report(results))
    failed = sum(not passed for _, passed, _ in results)
    print(f"Status: {'fail' if failed else 'pass'}: {failed} of {len(results)} check(s) failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
