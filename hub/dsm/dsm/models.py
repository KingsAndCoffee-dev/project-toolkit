"""Which local models are loaded on this computer right now. Run as a script it prints them as JSON."""
from __future__ import annotations

import json
import urllib.request

PORTS = (11500, 11434)  # the local bridge's private Ollama, then the normal one


def _get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=2) as reply:
        return json.load(reply)


def loaded(get=_get) -> list:
    found: dict = {}
    for port in PORTS:
        try:
            models = get(f"http://127.0.0.1:{port}/api/ps").get("models", [])
        except (OSError, ValueError):
            continue  # that server is not running: nothing is loaded in it
        for m in models:
            found[m["name"]] = {"name": m["name"], "gb": round(m.get("size", 0) / 1e9, 1)}
    return list(found.values())


if __name__ == "__main__":
    print(json.dumps(loaded()))
