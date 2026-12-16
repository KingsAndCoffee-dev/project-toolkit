#!/usr/bin/env python3
"""SETTINGS: manage user preferences for the Project Toolkit CLI and Web UI.

CONTACTS: nothing. Reads and writes a single JSON file on this computer.

    python3 tools/settings.py show
    python3 tools/settings.py get updates.mode
    python3 tools/settings.py set updates.mode notify
    python3 tools/settings.py reset

Location: $TOOLKIT_SETTINGS, else ~/.config/project-toolkit/settings.json. Stdlib only.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
from pathlib import Path
from typing import Any

DEFAULTS: dict[str, dict[str, Any]] = {
    "updates": {
        "mode": "manual",        # manual | notify
        "repo": "",              # optional GitHub repo URL or owner/repo
    },
    "workspace": {
        "projects_root": "",     # default folder for project repos
        "design_library": "",    # optional design-library path
    },
    "gates": {
        "default_mode": "full",  # full | fast
        "optional_checks": "auto",  # auto | strict | off
    },
    "ai": {
        "researcher_enabled": False,
        "mcp_transport": "stdio",  # stdio
    },
    "security": {
        "strict_network": True,
    },
    "ui": {
        "theme": "system",       # system | light | dark
        "reduced_motion": "system",  # system | on | off
        "auto_open_browser": True,
    },
}

CHOICES: dict[str, tuple[str, ...]] = {
    "updates.mode": ("manual", "notify"),
    "gates.default_mode": ("full", "fast"),
    "gates.optional_checks": ("auto", "strict", "off"),
    "ai.mcp_transport": ("stdio",),
    "ui.theme": ("system", "light", "dark"),
    "ui.reduced_motion": ("system", "on", "off"),
}


def settings_path() -> Path:
    env = os.environ.get("TOOLKIT_SETTINGS", "").strip()
    if env:
        return Path(env).expanduser()
    return Path.home() / ".config" / "project-toolkit" / "settings.json"


def load_settings(path: Path | None = None) -> dict[str, dict[str, Any]]:
    data = copy.deepcopy(DEFAULTS)
    target = path or settings_path()
    if not target.is_file():
        return data
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return data
    if isinstance(raw, dict):
        for sec, vals in raw.items():
            if sec in data and isinstance(vals, dict):
                for k, v in vals.items():
                    if k in data[sec]:
                        data[sec][k] = v
    return data


def save_settings(data: dict[str, dict[str, Any]], path: Path | None = None) -> Path:
    target = path or settings_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(data, indent=2, sort_keys=True) + "\n")
    return target


def parse_value(key: str, raw: Any) -> Any:
    sec, field = split_key(key)
    default = DEFAULTS[sec][field]
    if isinstance(default, bool):
        if isinstance(raw, bool):
            return raw
        low = str(raw).strip().lower()
        if low in ("true", "1", "yes", "on"):
            return True
        if low in ("false", "0", "no", "off"):
            return False
        raise ValueError(f"{key} expects true or false")
    val = str(raw).strip()
    if key in CHOICES and val not in CHOICES[key]:
        raise ValueError(f"{key} must be one of: {', '.join(CHOICES[key])}")
    return val


def split_key(key: str) -> tuple[str, str]:
    parts = key.split(".", 1)
    if len(parts) != 2 or parts[0] not in DEFAULTS or parts[1] not in DEFAULTS[parts[0]]:
        raise KeyError(f"Unknown setting: {key}")
    return parts[0], parts[1]


def set_value(key: str, raw: Any, path: Path | None = None) -> dict[str, dict[str, Any]]:
    sec, field = split_key(key)
    val = parse_value(key, raw)
    data = load_settings(path)
    data[sec][field] = val
    save_settings(data, path)
    return data


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show", help="Print all settings as JSON")
    g = sub.add_parser("get", help="Read one setting (section.key)")
    g.add_argument("key")
    s = sub.add_parser("set", help="Update one setting (section.key value)")
    s.add_argument("key")
    s.add_argument("value")
    sub.add_parser("reset", help="Reset all settings to defaults")
    args = parser.parse_args(argv)

    if args.cmd == "show":
        print(json.dumps(load_settings(), indent=2, sort_keys=True))
        return 0
    if args.cmd == "reset":
        save_settings(copy.deepcopy(DEFAULTS))
        print("Status: pass: settings reset to defaults")
        return 0
    try:
        if args.cmd == "get":
            sec, field = split_key(args.key)
            print(load_settings()[sec][field])
            return 0
        if args.cmd == "set":
            set_value(args.key, args.value)
            print(f"Status: pass: {args.key} updated")
            return 0
    except (KeyError, ValueError) as exc:
        print(f"Status: fail: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
