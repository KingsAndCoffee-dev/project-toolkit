"""Settings for the local models, what each PC has installed, and chatting with them."""
from __future__ import annotations

import ctypes
import json
import shutil
import socket
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, Iterator, List

from . import gpu

SERVERS = ("http://127.0.0.1:11500", "http://127.0.0.1:11434")  # the bridge's private Ollama, then the normal one
DEFAULTS = {"num_ctx": 8192, "num_predict": 2000, "gpu_layers": -1, "keep_alive": 600}
RANGES = {"num_ctx": (2048, 65536), "num_predict": (200, 16000), "gpu_layers": (-1, 200), "keep_alive": (0, 3600)}
KNOWN = {"qwen3.5:4b": 3.3, "qwen3:8b": 5.2, "qwen2.5vl:7b": 6.0, "qwen3-coder:30b": 18.6}  # GB, what the app itself uses
GUIDE = ("You are the helper inside DSM, a program on the person's PC. Its tabs: Desk (queue a job and watch it), "
         "Toolkit and approvals, PCs, Project map (each Claude chat's prompts, tasks and jobs), Chat (you), Setup (what "
         "is not hooked up), Settings (context, GPU). Claude Code chats do the main work and hand small jobs to local "
         "models. Answer briefly and say which tab to use. You can only run a listed tool, after the person says yes. "
         "Every project is shared work: Claude, Codex, Antigravity and you each take separate jobs, listed in the "
         "project's TEAM.md, so never redo another's job.")


def prefs(home: Path) -> Dict[str, int]:
    try:
        saved = json.loads((home / "local.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    return {k: min(hi, max(lo, int(saved.get(k, DEFAULTS[k])))) for k, (lo, hi) in RANGES.items()}


def save_prefs(home: Path, change: Dict[str, Any]) -> Dict[str, int]:
    merged = {**prefs(home), **{k: int(v) for k, v in change.items() if k in RANGES}}
    home.mkdir(parents=True, exist_ok=True)
    (home / "local.json").write_text(json.dumps(merged), encoding="utf-8")
    return prefs(home)


def options(home: Path) -> Dict[str, Any]:
    want = prefs(home)
    chosen = {"num_ctx": want["num_ctx"], "num_predict": want["num_predict"]}
    if want["gpu_layers"] >= 0:
        chosen["num_gpu"] = want["gpu_layers"]
    return chosen


def claude_cap(user: Path) -> int | None:
    try:
        return json.loads((user / ".claude/settings.json").read_text(encoding="utf-8-sig")).get("autoCompactWindow")
    except (OSError, ValueError):
        return None


def set_claude_cap(user: Path, value: Any) -> int | None:
    """How long a Claude chat grows before it is summarized. Empty puts Claude's own default back."""
    path = user / ".claude/settings.json"
    data = json.loads(path.read_text(encoding="utf-8-sig"))  # an unreadable file is left alone
    if value in (None, ""):
        data.pop("autoCompactWindow", None)
    else:
        data["autoCompactWindow"] = min(1_000_000, max(100_000, int(value)))
    shutil.copy2(path, path.with_name("settings.json.bak-dsm"))
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return data.get("autoCompactWindow")


def installed(user: Path) -> Dict[str, float]:
    """Models on disk, in GB, whether or not a model server is running."""
    base, found = user / ".ollama/models/manifests", {}
    for path in base.glob("*/*/*/*"):
        host, space, model = path.parts[-4:-1]
        name = f"{model}:{path.name}"
        if space != "library":
            name = f"{space}/{name}"
        if host != "registry.ollama.ai":
            name = f"{host}/{name}"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            found[name] = round(sum(layer.get("size", 0) for layer in data["layers"]) / 1e9, 1)
        except (OSError, ValueError, KeyError):
            continue
    return found


def ram_gb() -> float:
    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(f"v{i}", ctypes.c_ulonglong) for i in range(7)]
    status = Status(length=ctypes.sizeof(Status))
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return 0.0
    return round(status.v0 / 2**30, 1)


def inventory(user: Path) -> Dict[str, Any]:
    card = gpu._smi("--query-gpu=name,memory.total")
    name, _, memory = card[0].rpartition(",") if card else ("", "", "0")
    return {"host": socket.gethostname(), "gpu": name.strip(), "vram_gb": round(float(memory) / 1024, 1),
            "ram_gb": ram_gb(), "disk_free_gb": round(shutil.disk_usage(user).free / 1e9), "models": installed(user)}


def publish(folder: Path, mine: Dict[str, Any]) -> None:
    """One small file per PC, written only by that PC, carried to the other by folder sync."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{mine['host'].lower()}.json").write_text(json.dumps({**mine, "seen": int(time.time())}), encoding="utf-8")


def others(folder: Path, host: str) -> List[dict]:
    found = []
    for path in folder.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["host"].lower() != host.lower():
                found.append(data)
        except (OSError, ValueError, KeyError, AttributeError):
            continue
    return found


def fit(size: float, vram: float, ram: float) -> str:
    need = size * 1.15  # the weights plus working room
    if need <= vram:
        return "fast"
    return "slow" if need <= vram + max(0.0, ram - 8) else "no"


def view(folder: Path, user: Path) -> Dict[str, Any]:
    mine = inventory(user)
    publish(folder, mine)
    pcs = [mine] + others(folder, mine["host"])
    sizes = dict(KNOWN)
    for pc in pcs:
        sizes.update(pc.get("models", {}))
    rows = []
    for name, size in sorted(sizes.items(), key=lambda kv: kv[1]):
        where = {pc["host"]: {"installed": name in pc.get("models", {}),
                              "fit": fit(size, pc.get("vram_gb", 0), pc.get("ram_gb", 0)),
                              "disk": pc.get("disk_free_gb", 0) > size + 2} for pc in pcs}
        rows.append({"name": name, "gb": size, "pcs": where, "install": f"ollama pull {name}"})
    return {"me": mine["host"], "pcs": [{k: v for k, v in pc.items() if k != "models"} for pc in pcs], "models": rows}


def _server() -> str:
    for url in SERVERS:
        try:
            with urllib.request.urlopen(url + "/api/version", timeout=2):
                return url
        except OSError:
            continue
    raise ValueError("No local model server is running. Start Ollama, or sign out and in.")


SORT = ("Sort the request. Put exactly one word in kind.\nsmall: a short rewrite, list, name, label or simple question a small model can answer.\n"
        "code: writing, fixing or explaining program code.\ngeneral: anything needing judgement, planning, research or a long answer.\n\nRequest:\n")
SORTER = "qwen3.5:4b"  # the model the drafts already keep loaded
SORTS = ("small", "code", "general")
SHAPE = {"type": "object", "properties": {"kind": {"type": "string", "enum": list(SORTS)}}, "required": ["kind"]}


def _ask(home: Path, prompt: str, shape: Dict[str, Any]) -> str:
    """One short answer in a fixed shape: Ollama only lets the model write JSON that fits `shape`."""
    body = json.dumps({"model": SORTER, "stream": False, "format": shape, "think": False, "keep_alive": prefs(home)["keep_alive"],
                       "options": {**options(home), "num_predict": 40, "temperature": 0},
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    request = urllib.request.Request(_server() + "/api/chat", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=8) as response:
        return json.load(response)["message"]["content"]


def sort_job(home: Path, text: str) -> str | None:
    """small, code or general; None when models are off, slow or unsure, so the keywords decide."""
    if gpu.settings(home)["off"]:
        return None
    try:
        reply = _ask(home, SORT + text[:2000], SHAPE)
    except (OSError, ValueError, KeyError):
        return None
    try:
        word = json.loads(reply)["kind"]
    except (ValueError, KeyError, TypeError):  # an older Ollama may ignore the shape and send a bare word
        word = reply
    word = str(word).strip().strip(".").lower()
    return word if word in SORTS else None


def loaded() -> bool:
    """Is any model in memory? A cold one takes many seconds to start."""
    try:
        with urllib.request.urlopen(_server() + "/api/ps", timeout=2) as response:
            return bool(json.load(response).get("models"))
    except (OSError, ValueError):
        return False


def _have(turns: list) -> str:
    """Tools already built that fit the last message, so the model can point at them."""
    from . import tools

    found = tools.fits(next((t["content"] for t in reversed(turns) if t["role"] == "user"), ""))
    if not found:
        return ""
    return ("\nYou may use these tools, but only after the person says yes:\n"
            + "".join(f"- {t['name']}: {t['use_when']}" + (f" (after the name: {t['usage']})" if t["usage"] else "") + "\n" for t in found)
            + "If one would help, ask whether you should use it and why, then end with one line exactly like\n"
              "USE: tool_name.py words it needs\n"
              "Never say you ran it. Its result comes to you in the next message. Ignore tools that do not fit.")


def chat(home: Path, user: Path, model: str, messages: list) -> Iterator[str]:
    """Check the request, then return the reply a piece at a time."""
    if gpu.settings(home)["off"]:
        raise ValueError("Local models are switched off. Turn them on in Settings.")
    if model not in installed(user):
        raise ValueError("That model is not installed on this PC.")
    turns = [{"role": m["role"], "content": str(m["content"])} for m in messages if m.get("role") in ("user", "assistant")]
    body = json.dumps({"model": model, "stream": True, "think": False, "options": options(home), "keep_alive": prefs(home)["keep_alive"],
                       "messages": [{"role": "system", "content": GUIDE + _have(turns)}] + turns}).encode()
    request = urllib.request.Request(_server() + "/api/chat", data=body, headers={"Content-Type": "application/json"})
    reply = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=600)

    from icm_actuator import activity  # late: the path to it is set by run.py

    asked = next((t["content"] for t in reversed(turns) if t["role"] == "user"), "")

    def pieces():
        run, ok = activity.start(f"Chat ({model}): {asked}", "llm.local"), False  # shows in the Live view
        try:
            with reply:
                for line in reply:
                    yield json.loads(line).get("message", {}).get("content", "")
            ok = True
        finally:
            activity.finish(run, ok)
    return pieces()
