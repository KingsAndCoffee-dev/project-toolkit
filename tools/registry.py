#!/usr/bin/env python3
"""Toolkit Registry: permanent IDs, menu, scaffold, split flow, doctor, and undo. Stdlib only.

    python3 registry.py menu [--add]        Browse or add tools to .toolkit.json
    python3 registry.py areas               Generate icm/areas/*.md category menus
    python3 registry.py find "query"        Search tools offline
    python3 registry.py guide ID            Show ICM-actuator Markdown guide for a tool
    python3 registry.py new NAME            Scaffold a new compliant tool
    python3 registry.py add FILE            Register an existing tool with next ID
    python3 registry.py split ID            Split a large tool into IDa / IDb
    python3 registry.py doctor              Verify IDs, files, sizes, and git lock
    python3 registry.py status              Show tools active in current project
    python3 registry.py undo                Restore previous .toolkit.json
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REG_PATH = HERE / "registry.json"
MENU_MD = HERE.parent / "TOOLS-MENU.md"
PROJECT_CFG = Path.cwd() / ".toolkit.json"
UNDO_CFG = Path.cwd() / ".toolkit.json.bak"


def load_reg() -> dict:
    return json.loads(REG_PATH.read_text(encoding="utf-8"))


def save_reg(reg: dict) -> None:
    payload = "|".join(f"{k}:{v['file']}" for k, v in sorted(reg["tools"].items()))
    reg["id_hash"] = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
    REG_PATH.write_text(json.dumps(reg, indent=2) + "\n", encoding="utf-8")
    build_menu_md(reg)
    build_areas(reg)


def _cat_slug(cat: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", cat.lower()).strip("-")


def build_areas(reg: dict) -> None:
    areas_dir = HERE.parent / "icm" / "areas"
    areas_dir.mkdir(parents=True, exist_ok=True)
    by_cat: dict[str, list[dict]] = {}
    for t in reg["tools"].values():
        if t.get("status") == "active":
            by_cat.setdefault(t["category"], []).append(t)
    for cat, tools in sorted(by_cat.items()):
        slug = _cat_slug(cat)
        lines = [
            f"# {cat} (L2)",
            "",
            "Back to [icm/INDEX.md](../INDEX.md). Read only the L3 guide you need.",
            "",
            "| ID | Tool | Describer | File | Guide |",
            "| --- | --- | --- | --- | --- |",
        ]
        for t in sorted(tools, key=lambda x: x["id"]):
            stem = Path(t["file"]).stem
            lines.append(f"| `{t['id']}` | **{t['title']}** | *{t['describer']}* | `tools/{t['file']}` | [guide](../../docs/tools/{stem}.md) |")
        lines.append("")
        (areas_dir / f"{slug}.md").write_text("\n".join(lines), encoding="utf-8")


def build_menu_md(reg: dict) -> None:
    by_cat: dict[str, list[dict]] = {}
    for t in reg["tools"].values():
        if t.get("status") == "active":
            by_cat.setdefault(t["category"], []).append(t)
    lines = ["# Toolkit Menu", "", "Generated from `tools/registry.json`. Run `python3 tools/registry.py menu --add` to wire a project.", ""]
    lines += ["## Starter Packs", ""]
    for name, ids in reg.get("packs", {}).items():
        lines.append(f"- **{name}**: `{', '.join(ids)}`")
    lines.append("")
    for cat in sorted(by_cat):
        lines += [f"## {cat}", "", "| ID | Title | Describer | File | Guide |", "| --- | --- | --- | --- | --- |"]
        for t in sorted(by_cat[cat], key=lambda x: x["id"]):
            stem = Path(t["file"]).stem
            lines.append(f"| `{t['id']}` | **{t['title']}** | *{t['describer']}* | `{t['file']}` | [guide](docs/tools/{stem}.md) |")
        lines.append("")
    MENU_MD.write_text("\n".join(lines), encoding="utf-8")


def next_id(reg: dict) -> str:
    nums = [int(m.group(1)) for k in reg["tools"] if (m := re.fullmatch(r"T(\d+)", k))]
    return f"T{(max(nums, default=0) + 1):02d}"


def cmd_find(reg: dict, query: str) -> int:
    words = [w.lower() for w in query.split() if w]
    hits = [t for t in reg["tools"].values() if all(w in f"{t['id']} {t['title']} {t['describer']} {t['category']} {t['file']}".lower() for w in words)]
    for t in hits:
        print(f"{t['id']}  {t['title']} ({t['describer']}) -> {t['file']}")
    if not hits:
        print("No matching tools.")
    return 0


def cmd_new(reg: dict, name: str) -> int:
    clean = re.sub(r"[^a-z0-9_]", "_", name.lower().removesuffix(".py"))
    target = HERE / f"{clean}.py"
    if target.exists():
        print(f"FAIL already exists: {target}")
        return 1
    stub = f'''#!/usr/bin/env python3
"""One-line summary of {clean}. Stdlib only.

    python3 {clean}.py check [--dry-run]
"""

from __future__ import annotations

import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    dry = "--dry-run" in argv
    print(f"{clean}: ok (dry_run={{dry}})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
'''
    target.write_text(stub, encoding="utf-8")
    print(f"Created {target}. Register with: python3 tools/registry.py add {target.name}")
    return 0


def cmd_add(reg: dict, filename: str, title: str = "", describer: str = "", category: str = "Quality gates") -> int:
    fname = Path(filename).name
    if not (HERE / fname).exists():
        print(f"FAIL missing file: {HERE / fname}")
        return 1
    if any(t["file"] == fname for t in reg["tools"].values()):
        print(f"FAIL already registered: {fname}")
        return 1
    tid = next_id(reg)
    reg["tools"][tid] = {
        "id": tid,
        "file": fname,
        "category": category,
        "title": title or fname.removesuffix(".py").replace("_", " ").title(),
        "describer": describer or "Three word describer",
        "version": "1.0.0",
        "status": "active",
        "detect": [],
        "children": [],
    }
    save_reg(reg)
    print(f"Registered {tid} -> {fname}")
    return 0


def cmd_split(reg: dict, tid: str) -> int:
    if tid not in reg["tools"]:
        print(f"FAIL unknown ID: {tid}")
        return 1
    parent = reg["tools"][tid]
    for suffix in ("a", "b"):
        cid = f"{tid}{suffix}"
        if cid in reg["tools"]:
            print(f"FAIL child already exists: {cid}")
            return 1
    base = parent["file"].removesuffix(".py")
    for suffix in ("a", "b"):
        cid = f"{tid}{suffix}"
        reg["tools"][cid] = {
            "id": cid,
            "file": f"{base}_{suffix}.py",
            "category": parent["category"],
            "title": f"{parent['title']} {suffix.upper()}",
            "describer": parent["describer"],
            "version": "1.0.0",
            "status": "active",
            "detect": parent.get("detect", []),
            "children": [],
        }
        parent.setdefault("children", []).append(cid)
    save_reg(reg)
    print(f"Split {tid} into {tid}a and {tid}b (parent kept for compatibility)")
    return 0


def cmd_doctor(reg: dict) -> int:
    bad = 0
    payload = "|".join(f"{k}:{v['file']}" for k, v in sorted(reg["tools"].items()))
    expected = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
    if reg.get("id_hash") != expected:
        print("FAIL id_hash mismatch (hand-edited registry.json?)")
        bad += 1
    max_lines = int(reg.get("max_lines", 300))
    for tid, t in reg["tools"].items():
        if t.get("children"):
            continue
        p = HERE / t["file"]
        if not p.exists():
            print(f"FAIL {tid} points to missing file: {t['file']}")
            bad += 1
        elif p.suffix == ".py":
            n = len(p.read_text(encoding="utf-8", errors="ignore").splitlines())
            if n > max_lines:
                print(f"WARN {tid} ({t['file']}) is {n} lines (> {max_lines}); consider: registry.py split {tid}")
        if t.get("status", "active") == "active":
            guide = HERE.parent / "docs" / "tools" / f"{Path(t['file']).stem}.md"
            if not guide.is_file():
                print(f"FAIL {tid} ({t['file']}) missing guide: {guide.relative_to(HERE.parent)}")
                bad += 1
    registered = {t["file"] for t in reg["tools"].values()}
    for p in sorted(HERE.iterdir()):
        if p.is_file() and p.suffix in (".py", ".cjs", ".mjs", ".js") and not p.name.startswith("_") and p.name not in registered:
            print(f"FAIL unregistered tool in tools/: {p.name} (run: registry.py add {p.name})")
            bad += 1
    print("PASS" if not bad else f"{bad} problem(s)")
    return 1 if bad else 0


def cmd_menu(reg: dict, add: bool = False) -> int:
    cats = sorted({t["category"] for t in reg["tools"].values() if t.get("status") == "active"})
    for i, c in enumerate(cats, 1):
        count = sum(1 for t in reg["tools"].values() if t["category"] == c and t.get("status") == "active")
        print(f"  {i}. {c} ({count})")
    if not add:
        print("Run with --add to write .toolkit.json, or read TOOLS-MENU.md.")
        return 0
    raw = input("Enter tool IDs or pack name (e.g. T01,T07 or python-app): ").strip()
    ids = reg["packs"][raw] if raw in reg.get("packs", {}) else [x.strip() for x in raw.split(",") if x.strip()]
    unknown = [x for x in ids if x not in reg["tools"]]
    if unknown:
        print(f"FAIL unknown ID(s): {', '.join(unknown)}")
        return 1
    if PROJECT_CFG.exists():
        UNDO_CFG.write_text(PROJECT_CFG.read_text(encoding="utf-8"), encoding="utf-8")
    PROJECT_CFG.write_text(json.dumps({"tools": ids}, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {PROJECT_CFG} with {len(ids)} tool(s). Undo with: registry.py undo")
    return 0


def cmd_undo() -> int:
    if not UNDO_CFG.exists():
        print("Nothing to undo.")
        return 1
    PROJECT_CFG.write_text(UNDO_CFG.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Restored {PROJECT_CFG}")
    return 0


def cmd_status(reg: dict) -> int:
    if not PROJECT_CFG.exists():
        print("No .toolkit.json in current directory.")
        return 0
    ids = json.loads(PROJECT_CFG.read_text(encoding="utf-8")).get("tools", [])
    for tid in ids:
        t = reg["tools"].get(tid)
        print(f"{tid}: {t['title']} ({t['describer']})" if t else f"{tid}: UNKNOWN")
    return 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    reg = load_reg()
    if cmd == "find":
        return cmd_find(reg, " ".join(rest))
    if cmd == "guide" and rest:
        import tool_guides
        return tool_guides.cmd_show(rest[0])
    if cmd == "new" and rest:
        return cmd_new(reg, rest[0])
    if cmd == "add" and rest:
        return cmd_add(reg, rest[0])
    if cmd == "split" and rest:
        return cmd_split(reg, rest[0])
    if cmd == "doctor":
        return cmd_doctor(reg)
    if cmd == "menu":
        return cmd_menu(reg, add="--add" in rest)
    if cmd == "areas":
        build_areas(reg)
        print("Generated icm/areas/*.md")
        return 0
    if cmd == "undo":
        return cmd_undo()
    if cmd == "status":
        return cmd_status(reg)
    print(__doc__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
