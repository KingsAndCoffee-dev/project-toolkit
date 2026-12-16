#!/usr/bin/env python3
"""DESIGN SPEC: read and compare element maps (what a page is, not just how it looks).

CONTACTS: nothing. It reads two JSON files made by element_map.cjs.

    node tools/element_map.cjs PAGE.html --out spec.json          record a page (needs Playwright)
    python3 tools/design_spec.py summary spec.json                 the page as a readable layout: nesting, size, position, key styles
    python3 tools/design_spec.py compare BUILT.json REF.json       what your build misses, moves, resizes or restyles against the reference
        [--tol 8] [--width-ok]                                     pixel tolerance; --width-ok skips the same-width requirement

A screenshot is a picture; the reference spec holds the numbers behind it (positions, sizes, colours, fonts, radii). Record the built page at the
same width as the reference, then compare. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

STYLE_KEYS = ("color", "bg", "font", "size", "weight", "radius")
MAX_LINES = 60


def load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Status: fail: cannot read {path}: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("elements"), list):
        raise SystemExit(f"Status: fail: {path} is not an element map (make one with element_map.cjs)")
    return data


def norm(value: str) -> str:
    return re.sub(r"\s+", "", str(value)).lower()


def depth(elements: list[dict], row: dict) -> int:
    by_id = {e["id"]: e for e in elements}
    n, seen = 0, set()
    while row.get("parent", -1) in by_id and row["id"] not in seen:
        seen.add(row["id"])
        row = by_id[row["parent"]]
        n += 1
    return n


def summary(spec: dict) -> str:
    v, p = spec.get("viewport", {}), spec.get("page", {})
    lines = [f"# Layout of {spec.get('source', '?')} at {v.get('width')}x{v.get('height')} (page {p.get('w')}x{p.get('h')})", "",
             "Indented by nesting. Each line: element, text, x,y, size, then the styles that define it.", ""]
    for e in spec["elements"]:
        s = e.get("style", {})
        bits = [f"{k}={s[k]}" for k in ("bg", "color", "font", "size", "weight", "radius", "border", "shadow") if s.get(k) and s[k] not in ("0px",)]
        text = f' "{e["text"][:40]}"' if e.get("text") else ""
        lines.append(f'{"  " * depth(spec["elements"], e)}- {e["el"]}{text}  @{e["x"]},{e["y"]}  {e["w"]}x{e["h"]}  ' + " ".join(bits))
    return "\n".join(lines)


def keyed(spec: dict) -> dict[tuple, dict]:
    count: dict[tuple, int] = {}
    out = {}
    for e in spec["elements"]:
        base = (e["tag"], norm(e["text"])) if e.get("text") else (e["el"], "")
        count[base] = count.get(base, 0) + 1
        out[(*base, count[base])] = e
    return out


def compare(built: dict, ref: dict, tol: int, width_ok: bool = False) -> tuple[list[str], dict[str, int]]:
    notes: list[str] = []
    tally = {"missing": 0, "moved": 0, "resized": 0, "restyled": 0, "matched": 0}
    bw, rw = built.get("viewport", {}).get("width"), ref.get("viewport", {}).get("width")
    if bw != rw and not width_ok:
        raise SystemExit(f"Status: fail: the build was recorded at width {bw} and the reference at {rw}. Record both at the same width (element_map.cjs --width {rw}), or pass --width-ok.")
    mine = keyed(built)
    for key, r in keyed(ref).items():
        b = mine.get(key)
        label = r["el"] + (f' "{r["text"][:30]}"' if r.get("text") else "")
        if b is None:
            tally["missing"] += 1
            notes.append(f"MISSING   {label}  (reference at {r['x']},{r['y']} {r['w']}x{r['h']})")
            continue
        tally["matched"] += 1
        if abs(b["x"] - r["x"]) > tol or abs(b["y"] - r["y"]) > tol:
            tally["moved"] += 1
            notes.append(f"MOVED     {label}  built {b['x']},{b['y']}  reference {r['x']},{r['y']}")
        if abs(b["w"] - r["w"]) > tol or abs(b["h"] - r["h"]) > tol:
            tally["resized"] += 1
            notes.append(f"RESIZED   {label}  built {b['w']}x{b['h']}  reference {r['w']}x{r['h']}")
        diffs = [f"{k}: {b['style'].get(k, '')!s} -> should be {r['style'].get(k, '')!s}" for k in STYLE_KEYS
                 if norm(b.get("style", {}).get(k, "")) != norm(r.get("style", {}).get(k, ""))]
        if diffs:
            tally["restyled"] += 1
            notes.append(f"RESTYLED  {label}  " + "; ".join(diffs))
    return notes, tally


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("summary")
    s.add_argument("spec", type=Path)
    c = sub.add_parser("compare")
    c.add_argument("built", type=Path)
    c.add_argument("reference", type=Path)
    c.add_argument("--tol", type=int, default=8)
    c.add_argument("--width-ok", action="store_true")
    args = parser.parse_args(argv)
    if args.cmd == "summary":
        print(summary(load(args.spec)))
        print("\nStatus: pass")
        return 0
    notes, tally = compare(load(args.built), load(args.reference), args.tol, args.width_ok)
    for line in notes[:MAX_LINES]:
        print(line)
    if len(notes) > MAX_LINES:
        print(f"... {len(notes) - MAX_LINES} more")
    bad = tally["missing"] + tally["moved"] + tally["resized"] + tally["restyled"]
    print(f"\n{tally['matched']} matched, {tally['missing']} missing, {tally['moved']} moved, {tally['resized']} resized, {tally['restyled']} restyled")
    print("Status: pass" if not bad else f"Status: fail: {bad} difference(s) from the reference")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
