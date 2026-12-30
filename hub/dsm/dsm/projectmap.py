"""Project map: the Claude chats on this computer as project > prompt > tasks, subagents and model jobs.

Chat logs and the job queue are only read. The person's map edits are kept in their own file.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from icm_actuator.safety import redact_secrets

KEEP = 40  # newest prompts shown per project
UNLINKED = "Not linked to a chat"
_PLAN = "update_plan"
_CD = re.compile(r"""\bcd\s+(?:"([^"]+)"|'([^']+)')""")
_JOB = re.compile(r"^job (\d+)\b", re.M)
_NOISE = re.compile(r"<(system-reminder|pasted_content|local-command-\w+|command-\w+)\b.*?</\1\b[^>]*>", re.S)


_PASSWORD = re.compile(r"""\b(pass(?:word|wd|code)?|pwd|pin)(\s*(?:[:=]|\bis\b)\s*)("[^"]*"|'[^']*'|\S+)""", re.I)


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def _clean(text: str, limit: int) -> str:
    text = redact_secrets(" ".join(_NOISE.sub(" ", text).split()))
    return _PASSWORD.sub(r"\1\2[REDACTED_SECRET]", text)[:limit]


def _path(raw: str) -> str:
    raw = raw.replace("\\", "/")
    return re.sub(r"^/([a-zA-Z])/", lambda m: m.group(1).upper() + ":/", raw)


def _touch(prompt: dict, raw: str, weight: int) -> None:
    path = _path(raw)
    if "/scratchpad" in path or re.search(r"/\.claude/(?!worktrees/)", path):
        return
    prompt["touched"][path] = prompt["touched"].get(path, 0) + weight


def _take(state: dict, line: bytes) -> None:
    """Add one chat-log line to what is known about that chat."""
    if not any(k in line for k in (b'"type":"user"', b'"type": "user"', b'"tool_use"', b'custom-title')):
        return
    try:
        row = json.loads(line)
    except ValueError:
        return
    kind = row.get("type")
    if kind == "custom-title":
        state["title"] = str(row.get("customTitle", ""))[:80]
        return
    if row.get("isSidechain"):
        return
    content = (row.get("message") or {}).get("content")
    prompts = state["prompts"]
    last = prompts[-1] if prompts else None
    if kind == "user":
        results = [b for b in content if isinstance(b, dict) and b.get("type") == "tool_result"] if isinstance(content, list) else []
        for block in results:
            if block.get("tool_use_id") in state["asked"] and last:
                for found in _JOB.findall(_text(block.get("content"))):
                    if int(found) not in last["jobs"]:
                        last["jobs"].append(int(found))
        if results or row.get("isMeta") or row.get("isCompactSummary"):
            return
        origin = (row.get("origin") or {}).get("kind") or row.get("turnOrigin")
        if origin not in (None, "human"):
            return
        text = _clean(_text(content), 600)
        if not text or text.startswith(("<", "[Request interrupted")):
            return
        try:
            at = datetime.fromisoformat(str(row.get("timestamp", "")).replace("Z", "+00:00")).timestamp()
        except ValueError:
            return
        prompts.append({"id": str(row.get("uuid")), "at": at, "cwd": str(row.get("cwd", "")), "text": text,
                        "touched": {}, "tasks": {}, "agents": [], "jobs": [], "files": []})
        return
    if kind != "assistant" or not last or not isinstance(content, list):
        return
    for block in content:
        if not isinstance(block, dict) or block.get("type") != "tool_use":
            continue
        name, data = block.get("name", ""), block.get("input") or {}
        if name in ("Edit", "Write", "Read", "NotebookEdit") and data.get("file_path"):
            _touch(last, str(Path(_path(data["file_path"])).parent), 1 if name == "Read" else 3)
            if name != "Read":
                short = _path(data["file_path"]).rsplit("/", 1)[-1]
                if short not in last["files"] and len(last["files"]) < 12:
                    last["files"].append(short)
        elif name in ("Bash", "PowerShell"):
            for found in _CD.finditer(str(data.get("command", ""))):
                _touch(last, found.group(1) or found.group(2), 2)
        elif name.endswith(_PLAN):
            _plan(state["plan"], last["tasks"], data)
        elif name.endswith("wrap_up"):
            for task in last["tasks"]:
                last["tasks"][task] = "completed"
        elif name == "TaskCreate" and data.get("subject"):
            last["tasks"][_clean(data["subject"], 120)] = "pending"
        elif name in ("Agent", "Task"):
            last["agents"].append({"name": _clean(str(data.get("description", "subagent")), 80),
                                   "type": str(data.get("subagent_type") or "general")[:40]})
        elif name.endswith("orchestrate") and data.get("action") in ("ask", "research", "local"):
            state["asked"][block.get("id")] = 1


def _plan(plan: list, mine: dict, data: dict) -> None:
    """Follow the app's task list; a step touched during a prompt shows under that prompt."""
    def put(index: int, status: str) -> None:
        if 0 <= index < len(plan):
            plan[index][1] = status
            mine[plan[index][0]] = status

    if data.get("items"):
        plan[:] = [[_clean(str(i.get("content", "")), 120), i.get("status", "pending")] for i in data["items"]]
        mine.update({name: status for name, status in plan})
        return
    now = next((i for i, step in enumerate(plan) if step[1] == "in_progress"), None)
    if data.get("advance") and now is not None:
        put(now, "completed")
        put(next((i for i, step in enumerate(plan) if step[1] == "pending"), -1), "in_progress")
    for number in data.get("done") or []:
        put(int(number) - 1, "completed")
    if data.get("start"):
        put(int(data["start"]) - 1, "in_progress")


class ProjectMap:
    def __init__(self, logs: Path, db: Path, edits: Path):
        self.logs, self.db, self.edits = Path(logs), Path(db), Path(edits)
        self.chats: Dict[str, dict] = {}
        self.lock = threading.Lock()
        self.edit_lock = threading.RLock()
        self.folders: Dict[str, str] = {}
        self.built: Dict[str, Any] = {"projects": []}
        self.built_at = 0.0

    # ---- reading
    def _read(self) -> None:
        for log in self.logs.glob("*/*.jsonl"):
            try:
                size, mtime = log.stat().st_size, log.stat().st_mtime
                state = self.chats.get(str(log))
                if state is None or size < state["offset"]:
                    state = self.chats[str(log)] = {"offset": 0, "prompts": [], "title": "", "plan": [], "asked": {}}
                state["mtime"] = mtime
                if size == state["offset"]:
                    continue
                with open(log, "rb") as handle:
                    handle.seek(state["offset"])
                    for line in handle:
                        if not line.endswith(b"\n"):
                            break  # still being written; read it next time
                        state["offset"] += len(line)
                        _take(state, line)
            except OSError:
                continue

    def _jobs(self) -> Dict[int, dict]:
        try:
            con = sqlite3.connect(f"file:{self.db.as_posix()}?mode=ro", uri=True, timeout=5)
            try:
                rows = con.execute("SELECT id, cap, args, state, meta, created FROM jobs").fetchall()
            finally:
                con.close()
        except sqlite3.Error:
            return {}
        jobs = {}
        for number, cap, args, state, meta, created in rows:
            args, meta = _load(args), _load(meta)
            said = args.get("query") or args.get("prompt") or args.get("request") or args.get("path") or cap
            parents = re.findall(r"\d+", f"{meta.get('leads', '')} {args.get('leads', '')} {meta.get('audits', '')}")
            jobs[number] = {"id": number, "cap": cap, "state": state, "text": _clean(str(said), 160),
                            "created": created or 0, "parents": [int(p) for p in parents]}
        return jobs

    # ---- grouping
    def _project_of(self, folder: str) -> str:
        if folder not in self.folders:
            start = Path(folder.split("/.claude/worktrees/")[0])
            chain = [p for p in [start, *start.parents] if p != Path.home() and p != Path(p.anchor)]
            self.folders[folder] = str(
                next((p for p in chain if (p / ".git").exists()), None)
                or next((p for p in chain if (p / "WORKLOG.md").exists() or (p / "AGENTS.md").exists()), None)
                or start)
        return self.folders[folder]

    def _home_of(self, prompt: dict) -> str:
        weight: Counter = Counter()
        for folder, count in prompt["touched"].items():
            weight[self._project_of(folder)] += count
        repos = {k: v for k, v in weight.items() if (Path(k) / ".git").exists()}
        best = repos or weight
        return max(best, key=best.get) if best else self._project_of(_path(prompt["cwd"]))

    def build(self) -> Dict[str, Any]:
        with self.lock:
            self._read()
            jobs = self._jobs()
            prompts = []
            for chat, state in self.chats.items():
                for number, prompt in enumerate(state["prompts"]):
                    live = number == len(state["prompts"]) - 1 and time.time() - state["mtime"] < 120
                    prompts.append((prompt, state["title"] or Path(chat).stem[:8], live))
            prompts.sort(key=lambda item: item[0]["at"])

            owner: Dict[int, str] = {}
            for prompt, _, _ in prompts:
                for number in prompt["jobs"]:
                    owner.setdefault(number, prompt["id"])
            for number, job in sorted(jobs.items()):
                if number in owner:
                    continue
                parent = next((owner[p] for p in job["parents"] if p in owner), None)
                # a job the prompt hook queued itself appears seconds after the prompt
                near = next((p["id"] for p, _, _ in reversed(prompts) if 0 <= job["created"] - p["at"] <= 120), None)
                if parent or near:
                    owner[number] = parent or near
            mine: Dict[str, List[dict]] = {}
            for number, job in sorted(jobs.items()):
                mine.setdefault(owner.get(number, ""), []).append({k: job[k] for k in ("id", "cap", "state", "text")})

            groups: Dict[str, list] = {}
            for prompt, title, live in prompts:
                runs = mine.get(prompt["id"], [])
                states = {j["state"] for j in runs}
                status = ("waiting" if "needs-approval" in states else
                          "running" if live or states & {"running", "ready", "queued", "waiting"} else "done")
                groups.setdefault(self._home_of(prompt), []).append({
                    "id": prompt["id"], "at": prompt["at"], "chat": title, "text": prompt["text"], "status": status,
                    "tasks": [{"name": k, "status": v} for k, v in prompt["tasks"].items()],
                    "agents": prompt["agents"][:20], "jobs": runs, "files": prompt["files"]})
            projects = [{"name": Path(k).name, "path": k, "total": len(v), "prompts": v[-KEEP:]} for k, v in groups.items()]
            projects.sort(key=lambda p: -p["prompts"][-1]["at"])
            if mine.get(""):
                loose = mine[""][-KEEP:]
                projects.append({"name": UNLINKED, "path": "", "total": 1, "prompts": [{
                    "id": "loose", "at": 0, "chat": "", "text": "Jobs run from the dashboard or older chats",
                    "status": "done", "tasks": [], "agents": [], "jobs": loose, "files": []}]})
            self.built = {"projects": projects}
            self.built_at = time.time()
        return {**self.built, "edits": self._doc()}

    def latest(self) -> Dict[str, Any]:
        """For the page: answer at once with the last map and refresh it behind."""
        if not self.built_at:
            return self.build()
        if time.time() - self.built_at > 4 and not self.lock.locked():
            threading.Thread(target=self.build, daemon=True).start()
        return {**self.built, "edits": self._doc()}

    # ---- the person's own edits
    def _doc(self) -> dict:
        with self.edit_lock:
            doc = _load_file(self.edits)
        return {"nodes": doc.get("nodes", {}), "added": doc.get("added", []), "links": doc.get("links", [])}

    def _ids(self, doc: dict) -> set:
        ids = {a["id"] for a in doc["added"]}
        for project in self.built["projects"]:
            ids.add("p:" + project["path"])
            for q in project["prompts"]:
                ids.add("q:" + q["id"])
                ids.update(f"t:{q['id']}:{t['name']}" for t in q["tasks"])
                ids.update(f"a:{q['id']}:{i}" for i in range(len(q["agents"])))
                ids.update(f"j:{j['id']}" for j in q["jobs"])
        return ids

    def edit(self, change: dict) -> dict:
        with self.edit_lock:
            return self._edit(change)

    def _edit(self, change: dict) -> dict:
        if not self.built_at:
            self.build()
        saved = _load_file(self.edits)
        doc, history = self._doc(), saved.get("history", [])
        before = json.loads(json.dumps(doc))
        op, ids = change.get("op"), self._ids(doc)

        def known(key: str) -> str:
            if change.get(key) not in ids:
                raise ValueError("that node is no longer on the map")
            return change[key]

        fields = {k: str(change[k])[:500] for k in ("name", "note", "status", "agent") if k in change}
        if "hidden" in change:
            fields["hidden"] = change["hidden"] is True
        if "pos" in change:
            fields["pos"] = [round(float(change["pos"][0])), round(float(change["pos"][1]))]
        if op == "set":
            doc["nodes"].setdefault(known("id"), {}).update(fields)
        elif op == "add":
            number = 1 + max([int(a["id"][2:]) for a in doc["added"]], default=0)
            doc["added"].append({"id": f"u:{number}", "parent": known("parent"), "name": fields.get("name", "New node")})
        elif op == "link":
            doc["links"].append([known("a"), known("b")])
        elif op == "delete":  # only nodes the person added; the rest can be hidden
            node = known("id")
            doc["added"] = [a for a in doc["added"] if a["id"] != node]
            doc["links"] = [pair for pair in doc["links"] if node not in pair]
        elif op == "undo":
            if history:
                doc = history.pop()
        else:
            raise ValueError("unknown map change")
        if op != "undo":
            history = (history + [before])[-50:]
        self.edits.parent.mkdir(parents=True, exist_ok=True)
        temp = self.edits.with_suffix(".tmp")
        temp.write_text(json.dumps({**doc, "history": history}), encoding="utf-8")
        temp.replace(self.edits)
        return doc


def _load(text: Any) -> dict:
    try:
        value = json.loads(text or "{}")
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _load_file(path: Path) -> dict:
    try:
        return _load(path.read_text(encoding="utf-8"))
    except OSError:
        return {}
