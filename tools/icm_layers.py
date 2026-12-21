#!/usr/bin/env python3
"""Layer an ICM folder: short INDEX -> one router per area -> workflow. Checks nothing is unlisted.

    python3 icm_layers.py build   (run from the project root)
    python3 icm_layers.py check

Config is `icm/workflows.json`:

    {
      "areas": {"worker": "One-line note for the area router"},
      "workflows": {"icm/foo": {"status": "active", "area": "worker", "kind": "staged"}},
      "plans_only": ["bar"]
    }

Status `done` or `reference` is listed under "read only if asked". Folders beginning with `_`
and `areas` are skipped. Pure pathlib and UTF-8, so it behaves the same on macOS, Windows and
Linux. Stdlib only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ICM = Path("icm")
OLD = ("done", "reference")


def load() -> dict:
    path = ICM / "workflows.json"
    if not path.exists():
        raise SystemExit("No icm/workflows.json. See the docstring in icm_layers.py.")
    return json.loads(path.read_text(encoding="utf-8"))


def build(cfg: dict) -> None:
    (ICM / "areas").mkdir(exist_ok=True)
    by_area: dict[str, list[tuple[str, dict]]] = {}
    for path, meta in cfg["workflows"].items():
        by_area.setdefault(meta["area"], []).append((path, meta))
    for area, rows in by_area.items():
        live = [r for r in rows if r[1]["status"] not in OLD]
        old = [r for r in rows if r[1]["status"] in OLD]
        text = [f"# Area: {area}", "", cfg.get("areas", {}).get(area, ""), "", "## Live", ""]
        text += [f"- [{p}](../../{p}/AGENTS.md) `{m['status']}` `{m.get('kind', '')}`" for p, m in live] or ["- none"]
        text += ["", "## Reference / done (read only if asked)", ""]
        text += [f"- [{p}](../../{p}/AGENTS.md) `{m['status']}`" for p, m in old] or ["- none"]
        (ICM / "areas" / f"{area}.md").write_text("\n".join(text) + "\n", encoding="utf-8")
    index = ["# ICM index (pick an area)", "", "| Area | Live | Open |", "| --- | --- | --- |"]
    for area, rows in sorted(by_area.items()):
        live = sum(1 for _, m in rows if m["status"] not in OLD)
        index.append(f"| {area} | {live} | [areas/{area}.md](areas/{area}.md) |")
    (ICM / "INDEX.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    print(f"built icm/INDEX.md and {len(by_area)} area file(s)")


def check(cfg: dict) -> int:
    listed = {Path(p).name for p in cfg["workflows"]} | set(cfg.get("plans_only", []))
    bad = [d.name for d in ICM.iterdir() if d.is_dir() and not d.name.startswith("_") and d.name != "areas" and d.name not in listed]
    for name in bad:
        print(f"FAIL unlisted ICM folder: icm/{name}")
    print("PASS" if not bad else f"{len(bad)} unlisted")
    return 1 if bad else 0


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        raise SystemExit(0)
    config = load()
    if sys.argv[1:2] == ["build"]:
        build(config)
    else:
        raise SystemExit(check(config))
