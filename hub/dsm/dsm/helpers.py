"""Codex and Antigravity helpers for a lead that has Go, asked for through the project's TEAM.md.

The lead runs a small script kept in <project>/.team (team.py plus the commands below). It only writes TEAM.md and a
request file. The dashboard, watching while the lead's turn runs, starts the helper itself, so it works from inside a
sandbox, Stop ends it, Home shows it, and nothing starts before Go. At most MOST at once over all leads.
"""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from . import team

MOST = 2
CLI = ".team/cli.py"
NO_MCP = ("You run unattended: MCP tools (toolkit_actuator, toolkit_find, orchestrate) are refused here, whatever the project "
          "rules say. Do not call them; use plain shell commands and files.")

_MAIN = r'''

# --- what a lead may run: python -I .team/cli.py ... -------------------------
def _main():
    import os, sys, time
    words = sys.argv[1:]
    folder = Path(__file__).resolve().parent.parent
    home = folder / ".team"

    def option(name):
        return words[words.index(name) + 1] if name in words[:-1] else ""

    verb, what = (words + ["", ""])[:2]
    try:
        if verb == "add":
            owner = option("--owner")
            if owner not in ("codex", "antigravity"):
                raise ValueError("--owner must be codex or antigravity")
            print("Job " + add(folder, what, owner, [f for f in option("--files").split(",") if f]) + " added.")
        elif verb == "done":
            set_status(folder, what, "done", reviewer=option("--reviewer"))
            print("Job " + what + " is done.")
        elif verb == "list":
            print((folder / "TEAM.md").read_text(encoding="utf-8"))
        elif verb in ("run", "result") and what.isdigit():
            request, result = home / ("run-" + what + ".request"), home / ("run-" + what + ".result")
            if verb == "run":
                if result.exists():
                    result.unlink()
                request.write_text("run", encoding="utf-8")
            start = time.time()
            while not result.exists():
                if request.exists() and time.time() - start > float(os.environ.get("TEAM_WAIT", "20")):
                    request.unlink()
                    sys.exit("Refused: no Lodestar lead with Go is watching this project.")
                if time.time() - start > 540:
                    sys.exit("Still running. Ask again with: result " + what)
                time.sleep(0.3)
            sys.stdout.buffer.write(result.read_bytes())
        else:
            sys.exit('Use: add "job" --owner codex --files a,b | run ID | result ID | done ID --reviewer NAME | list')
    except (ValueError, KeyError, OSError) as exc:
        sys.exit("Not done: " + str(exc))


_main()
'''


def source() -> str:
    """The script put in a project: team.py itself, then the commands."""
    return Path(team.__file__).read_text(encoding="utf-8").replace("\r\n", "\n") + _MAIN


def ours(folder: Path) -> bool:
    """Is the script in this project exactly the one we wrote? A changed one gets no free pass."""
    try:
        return (folder / CLI).read_bytes() == source().encode("utf-8")
    except OSError:
        return False


def prepare(folder: Path) -> None:
    place = folder / ".team"
    if not place.resolve().is_relative_to(folder.resolve()):
        return
    place.mkdir(exist_ok=True)
    for old in [*place.glob("*.request"), *place.glob("*.result")]:
        old.unlink()
    (place / ".gitignore").write_text("*\n", encoding="utf-8")
    (folder / CLI).write_bytes(source().encode("utf-8"))


class Helpers:
    """The helpers of one lead turn. launch(program, brief) -> (argv, stdin, parser) belongs to the lead engine."""

    running = 0  # over every lead
    lock = threading.RLock()

    def __init__(self, folder: Path, launch: Callable, spent: Callable, tree: Callable, env: Callable,
                 heard: Callable = lambda helper, messages, parser: None) -> None:
        self.folder, self.launch, self.spent, self.tree, self.env, self.heard = folder, launch, spent, tree, env, heard
        self.live: Dict[str, Dict[str, Any]] = {}
        self.closed = threading.Event()
        threading.Thread(target=self._watch, daemon=True).start()

    def show(self) -> List[Dict[str, str]]:
        return [{"id": i, "job": h["job"], "program": h["program"]} for i, h in list(self.live.items())]

    def stop(self, ident: str) -> bool:
        helper = self.live.get(ident)
        if not helper:
            return False
        helper["stopped"] = True
        helper["end"]()
        return True

    def close(self) -> None:
        with self.lock:
            self.closed.set()
        for ident in list(self.live):
            self.stop(ident)

    def _watch(self) -> None:
        while not self.closed.wait(0.3):
            for request in (self.folder / ".team").glob("run-*.request"):
                found = re.fullmatch(r"run-(\d{1,6})\.request", request.name)
                try:
                    request.unlink()
                    if found:
                        self._start(found.group(1))
                except OSError:
                    continue

    def _answer(self, ident: str, text: str) -> None:
        place = self.folder / ".team"
        temp = place / f"run-{ident}.tmp"
        temp.write_bytes((text.rstrip() + "\n").encode("utf-8", "replace"))
        os.replace(temp, place / f"run-{ident}.result")

    def _status(self, ident: str, status: str) -> None:
        with self.lock:
            try:
                team.set_status(self.folder, ident, status)
            except (ValueError, KeyError, OSError):
                pass

    def _start(self, ident: str) -> None:
        with self.lock:
            if self.closed.is_set() or ident in self.live:
                return
            if Helpers.running >= MOST:
                return self._answer(ident, f"Not started: {MOST} helpers are already working. Run it again when one is done.")
            try:
                brief = team.brief(self.folder, ident)
                row = team._find(team._read(self.folder)[2], ident)[1]
                job, program = row[1], row[2]
                argv, stdin, parser = self.launch(program, f"{brief}\n{NO_MCP}")
                errors = tempfile.TemporaryFile()
                posix = {} if os.name == "nt" else {"start_new_session": True}
                proc = subprocess.Popen(argv, cwd=str(self.folder), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=errors, env=self.env(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                        **posix)
            except (ValueError, KeyError, OSError) as exc:
                return self._answer(ident, f"Not started: {exc}")
            self.live[ident] = {"job": job, "program": program, "end": self.tree(proc), "stopped": False}
            Helpers.running += 1
            self._status(ident, "working")
        threading.Thread(target=self._run, args=(ident, proc, parser, stdin, errors), daemon=True).start()

    def _run(self, ident: str, proc, parser, stdin: Optional[str], errors) -> None:
        said: List[str] = []
        helper = self.live[ident]

        def feed() -> None:
            try:
                proc.stdin.write((stdin or "").encode("utf-8"))
                proc.stdin.close()
            except (OSError, ValueError):
                pass

        try:
            threading.Thread(target=feed, daemon=True).start()
            self.heard(helper, [("start", helper["job"])], None)
            for raw in iter(lambda: proc.stdout.readline(4_000_000), b""):
                messages = parser.line(raw.decode("utf-8", "replace"))
                said += [text for who, text in messages if who == "lead"]
                self.heard(helper, messages, parser)
            code = proc.wait()
            failed = helper["stopped"] or bool(code or parser.failed)
            self._status(ident, "failed" if failed else "review")
            why = "Stopped." if helper["stopped"] else (parser.failed or f"It ended with code {code}.") if failed else ""
            self.spent(helper, parser)
            self._answer(ident, "\n".join(filter(None, [why, *said])) or "It finished without saying anything.")
        except OSError:
            pass
        finally:
            helper["end"]()
            errors.close()
            proc.stdout.close()
            with self.lock:
                self.live.pop(ident, None)
                Helpers.running -= 1


# --- the queue job any chat can ask for, run after the person's yes -------------

SKIP = {".git", ".team", "node_modules", "__pycache__", ".venv"}


def _snapshot(folder: Path) -> Dict[str, tuple]:
    seen: Dict[str, tuple] = {}
    for place, folders, names in os.walk(folder):
        folders[:] = [f for f in folders if f not in SKIP]
        for name in names:
            path = Path(place) / name
            try:
                info = path.stat()
            except OSError:
                continue
            seen[path.relative_to(folder).as_posix()] = (info.st_mtime_ns, info.st_size)
        if len(seen) > 20000:
            break
    return seen


def edit_problem(args: Dict[str, str]) -> str:
    if args["program"] not in ("codex", "antigravity"):
        return "program must be codex or antigravity"
    try:
        team._field(args["job"])
        team._files([f for f in args["files"].split(",") if f])
    except ValueError as exc:
        return str(exc)
    return ""


def edit(args: Dict[str, str], folder: Path, command: Callable, run: Callable, parser, env: Dict[str, str]) -> Dict[str, Any]:
    """Claim the job and files in TEAM.md, run one unattended writer in the folder, say what changed."""
    program, files = args["program"], team._files([f for f in args["files"].split(",") if f])
    with Helpers.lock:
        ident = team.add(folder, args["job"], program, files)  # refuses a file or job someone else has open
        team.set_status(folder, ident, "working")
    status = "failed"
    try:
        line, said = command(program, f"{team.brief(folder, ident)}\n{NO_MCP}")
        before = _snapshot(folder)
        done = run(line, cwd=str(folder), input=said or "", env=env, capture_output=True, text=True, encoding="utf-8",
                   errors="replace", timeout=3600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        after = _snapshot(folder)
        words = [text for raw in done.stdout.splitlines() for who, text in parser.line(raw) if who == "lead"]
        changed = sorted(n for n in {*before, *after} if before.get(n) != after.get(n) and n not in ("TEAM.md", "TEAM.md.lock"))
        outside = [n for n in changed if not any(n.casefold() == f.casefold() or n.casefold().startswith(f.casefold() + "/")
                                                 for f in files)]
        out = [f"Changed files: {', '.join(changed) or 'none'}"]
        out += [f"Changed but NOT in its list: {', '.join(outside)}"] if outside else []
        out += [f"Job {ident} in TEAM.md waits for a review.", *words]
        ok = not (done.returncode or parser.failed)
        status = "review" if ok else "failed"
        return {"ok": ok, "output": "\n".join(out), "usage": {},
                "error": "" if ok else parser.failed or done.stderr.strip()[-600:] or f"it ended with code {done.returncode}"}
    finally:  # Stop and every failure free the files again
        with Helpers.lock:
            team.set_status(folder, ident, status)
