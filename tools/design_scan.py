#!/usr/bin/env python3
"""Design multitool: measure a project's UI code, judge it against its design profile, suggest edits.

    python3 design_scan.py PROJECT_FOLDER [--src client/src ...] [--profile NAME] [--dry]

The profile is design-library/profiles/NAME/PROFILE.md (or $TOOLKIT_DESIGN) (NAME defaults to the folder name). Missing: it is
created from the scan. Existing: only the block between the auto markers is rewritten, so hand-written rules are
never touched. --dry writes the report only. Report: PROJECT_FOLDER/.toolkit/design-report.md. Stdlib only.
"""

from __future__ import annotations

import argparse
import datetime
import re
import sys
from collections import Counter
from pathlib import Path

import design_library
import ui_check

_lib = design_library.library_dir()
PROFILES = (_lib / "profiles") if _lib else (design_library.HERE.parent / "design-library" / "profiles")
START, END = "<!-- design-scan:start -->", "<!-- design-scan:end -->"
STYLE_SUFFIXES = {".css", ".scss", ".html", ".tsx", ".jsx", ".vue", ".svelte", ".js", ".ts"}
HEX = re.compile(r"(?<![\w&/])#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
RADIUS = re.compile(r"border-radius\s*:\s*(\d+(?:\.\d+)?)px")
FAMILY = re.compile(r"""font(?:-family)?\s*:[^;{}\n]*?['"]([A-Z][\w ]+)['"]""")
SIZE = re.compile(r"font-size\s*:\s*(\d+(?:\.\d+)?)px")
GENERIC = {"inherit", "system-ui", "sans-serif", "serif", "monospace", "ui-monospace", "var", "initial", "apple-system"}


def norm(value: str) -> str:
    value = value.upper()
    return "#" + ("".join(c * 2 for c in value) if len(value) == 3 else value)


def distance(a: str, b: str) -> float:
    return sum((int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) ** 2 for i in (1, 3, 5)) ** 0.5


def measure(folders: list[Path]) -> dict:
    found = {key: Counter() for key in ("colors", "radii", "fonts", "sizes", "slop")}
    for path in ui_check.sources([str(f) for f in folders]):
        if path.suffix not in STYLE_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        found["colors"].update(norm(m) for m in HEX.findall(text))
        found["radii"].update(float(m) for m in RADIUS.findall(text))
        found["fonts"].update(m.strip() for m in FAMILY.findall(text) if m.strip().lower() not in GENERIC and not m.startswith("-"))
        found["sizes"].update(float(m) for m in SIZE.findall(text))
        found["slop"].update(rule for rule, *_ in ui_check.scan(path, set()))
    return found


def suggestions(found: dict, profile: str) -> list[str]:
    out = []
    palette = {norm(m) for m in HEX.findall(profile)}
    if palette:
        used = sum(found["colors"].values()) or 1
        off = [(c, n) for c, n in found["colors"].most_common() if c not in palette]
        out.append(f"{100 - round(100 * sum(n for _, n in off) / used)}% of color uses are profile colors.")
        near = [(c, n, min(palette, key=lambda p: distance(c, p))) for c, n in off]
        swaps = [(c, n, p) for c, n, p in near if distance(c, p) <= 28][:10]
        out += [f"Swap `{c}` ({n} uses) for profile `{p}`: nearly the same." for c, n, p in swaps]
        out += [f"`{c}` ({n} uses) is not in the profile: add it there or replace it." for c, n, p in near if distance(c, p) > 28 and n >= 5][:10]
    missing = [f for f, _ in found["fonts"].most_common(6) if f.lower() not in profile.lower()]
    if missing:
        out.append(f"Fonts used but not named in the profile: {', '.join(missing)}.")
    if found["radii"]:
        ladder = [r for r, _ in found["radii"].most_common(6)]
        stray = sum(n for r, n in found["radii"].items() if r not in ladder)
        if stray:
            out.append(f"{stray} corner radii fall outside the six most used ({', '.join(f'{r:g}' for r in sorted(ladder))}px): move them onto those.")
    small = sum(n for s, n in found["sizes"].items() if 0 < s < 14)
    if small:
        out.append(f"{small} font sizes under 14px.")
    out += [f"{rule}: {count} ({ui_check.FIXES[rule]})." for rule, count in found["slop"].most_common()]
    return out


def block(found: dict, advice: list[str]) -> str:
    top = lambda key, count, unit="": ", ".join(f"{k:g}{unit} ({n})" if isinstance(k, float) else f"{k} ({n})" for k, n in found[key].most_common(count)) or "none"
    lines = [START, f"## Scan findings (auto, {datetime.date.today()})",
             "Rewritten by `project-toolkit/tools/design_scan.py`; edit the profile above, not this block.", "",
             f"- **Colors in code:** {top('colors', 12)}", f"- **Corner radii:** {top('radii', 8, 'px')}",
             f"- **Fonts:** {top('fonts', 6)}", f"- **Font sizes:** {top('sizes', 8, 'px')}", "",
             "### Suggested edits", *[f"{i}. {s}" for i, s in enumerate(advice, 1)], END]
    return "\n".join(lines)


def merge(profile: str, new: str) -> str:
    if START in profile and END in profile:
        return profile[:profile.index(START)] + new + profile[profile.index(END) + len(END):]
    return profile.rstrip() + "\n\n" + new + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("project", type=Path)
    parser.add_argument("--src", nargs="+")
    parser.add_argument("--profile")
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")
    project = args.project.resolve()
    folders = [project / s for s in args.src] if args.src else [project / s for s in ("src", "client/src", "client", "web") if (project / s).is_dir()][:1] or [project]
    missing = [str(f) for f in folders if not f.is_dir()]
    if missing:
        print(f"Status: fail: no such folder: {', '.join(missing)}")
        return 1
    found = measure(folders)
    name = args.profile or project.name
    target = PROFILES / name / "PROFILE.md"
    existing = target.read_text(encoding="utf-8") if target.is_file() else ""
    # judge only against the hand-written part, never against our own last findings
    written = existing[:existing.index(START)] if START in existing else existing
    new = block(found, suggestions(found, written))
    report = project / ".toolkit/design-report.md"
    report.parent.mkdir(exist_ok=True)
    report.write_text(f"# Design scan: {project.name}\n\nProfile: {target if existing else 'none yet'}\n\n{new}\n", encoding="utf-8")
    if not args.dry:
        target.parent.mkdir(parents=True, exist_ok=True)
        heading = f"# {name}: design profile\n\nCreated from a scan of the code. Confirm these choices, then edit freely.\n"
        target.write_text(merge(existing or heading, new), encoding="utf-8")
    print(new)
    print(f"Status: pass: report {report}" + ("" if args.dry else f"; profile {'updated' if existing else 'created'} {target}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
