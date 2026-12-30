"""The AIs the Chat page offers. To add one later: make its capability in caps.py, then add one entry here.

`cost` is what the person is told: "free" runs on their computers, "plan" counts against a subscription's limit
with no extra money, "per-use" would be billed for every message (none today: caps.py strips paid API keys).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from . import caps, local

CLOUD = [
    {"id": "claude", "name": "Claude", "cap": "llm.claude", "find": caps.find_claude, "cost": "plan",
     "what": "Made by Anthropic. Answers questions and drafts text. It cannot change your files here."},
    {"id": "codex", "name": "Codex", "cap": "llm.codex", "find": caps.find_codex, "cost": "plan",
     "what": "Made by OpenAI. Good with code and error messages. It can read but not change files."},
    {"id": "antigravity", "name": "Antigravity", "cap": "llm.antigravity", "find": caps.find_agy, "cost": "plan",
     "what": "Made by Google (Gemini). Good for research notes and comparing choices."},
]


def view(folder: Path, user: Path, kit: str = "") -> Dict[str, Any]:
    mine = local.view(folder, user)
    me = mine["me"]
    return {"local": [{"name": m["name"], "gb": m["gb"], "fit": m["pcs"][me]["fit"]}
                      for m in mine["models"] if m["pcs"][me]["installed"]],
            "cloud": [{**{k: v for k, v in c.items() if k != "find"}, "here": bool(c["find"]())} for c in CLOUD],
            "kit": kit}
