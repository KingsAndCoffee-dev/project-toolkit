#!/usr/bin/env python3
"""One owner per capability: fail when a new file bypasses the owner module.

    python3 owner_gate.py check      (run from the project root; the default)
    python3 owner_gate.py baseline   record today's bypasses so only NEW ones fail

Config lives in `.owner-gate.json` at the project root:

    {
      "scan": ["src/**/*.py"],
      "capabilities": {
        "ffmpeg": {"owners": ["media.py", "config.py"], "pattern": "ffmpeg_bin\\\\("},
        "sqlite": {"owners": ["db.py"], "pattern": "sqlite3\\\\.connect"}
      },
      "baseline": ".owner-gate-baseline.json"
    }

`owners` are file names or glob patterns matched against the path. Works the same on macOS,
Windows and Linux (pathlib only, UTF-8, no shell). Stdlib only. Exit 1 on a new bypass.
"""

from __future__ import annotations

import fnmatch
import json
import re
import sys
from pathlib import Path

CONFIG = ".owner-gate.json"


def load(root: Path) -> dict:
    path = root / CONFIG
    if not path.exists():
        raise SystemExit(f"No {CONFIG} in {root}. See the docstring in owner_gate.py.")
    return json.loads(path.read_text(encoding="utf-8"))


def is_owner(rel: str, owners: list[str]) -> bool:
    return any(fnmatch.fnmatch(rel, o) or fnmatch.fnmatch(Path(rel).name, o) for o in owners)


def scan(root: Path, cfg: dict) -> dict[str, list[str]]:
    files = sorted({p for pattern in cfg["scan"] for p in root.glob(pattern) if p.is_file()})
    found: dict[str, list[str]] = {}
    for name, spec in cfg["capabilities"].items():
        rx = re.compile(spec["pattern"])
        hits = []
        for f in files:
            rel = f.relative_to(root).as_posix()
            if is_owner(rel, spec["owners"]):
                continue
            if rx.search(f.read_text(encoding="utf-8", errors="ignore")):
                hits.append(rel)
        found[name] = hits
    return found


def main(argv: list[str]) -> int:
    root = Path.cwd()
    cfg = load(root)
    base_path = root / cfg.get("baseline", ".owner-gate-baseline.json")
    found = scan(root, cfg)
    if argv[:1] == ["baseline"]:
        base_path.write_text(json.dumps(found, indent=2) + "\n", encoding="utf-8")
        for name, hits in found.items():
            print(f"{name}: {len(hits)} known bypass(es)")
        return 0
    base = json.loads(base_path.read_text(encoding="utf-8")) if base_path.exists() else {}
    bad = 0
    for name, hits in found.items():
        for hit in hits:
            if hit not in base.get(name, []):
                print(f"FAIL {hit} bypasses the '{name}' owner: {', '.join(cfg['capabilities'][name]['owners'])}")
                bad += 1
        for gone in set(base.get(name, [])) - set(hits):
            print(f"ok   {gone} no longer bypasses '{name}' (run baseline to ratchet)")
    print("PASS" if not bad else f"{bad} new bypass(es)")
    return 1 if bad else 0


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        raise SystemExit(0)
    raise SystemExit(main(sys.argv[1:]))
