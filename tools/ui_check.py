#!/usr/bin/env python3
"""Find UI slop in front-end source. See docs/UI-RULES.md.

    python3 path/to/ui_check.py src [more folders]   (run from your project root)
    python3 path/to/ui_check.py src --list           every finding, with how to fix it
    python3 path/to/ui_check.py src --update         record lower counts as the new limit

The first run records .toolkit/ui-baseline.json; after that only new findings fail.
Optional .toolkit/ui.json: {"radii": [4, 8, 12]} also flags corner radii off your scale.
Silence a known false positive with a comment on the line or the line above: roast-ignore  (all rules) or
roast-ignore: PILL,EMOJI  (named rules). Or list globs in .toolkit/ui-ignore.json:
{"files": ["src/vendor/*"], "rules": {"EMOJI": ["src/i18n/*"]}}
Findings are leads with a severity (HIGH blocks users, MED hurts consistency, LOW is taste). For what regex cannot
see (contrast, tap size, overflow, focus), run tools/ui_render.cjs against the rendered page.
Reads CSS, JS, TS, HTML, Vue, Svelte and message JSON line by line, so treat findings as leads. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from fnmatch import fnmatch
from pathlib import Path

BASELINE = Path(".toolkit/ui-baseline.json")
CONFIG = Path(".toolkit/ui.json")
IGNORE = Path(".toolkit/ui-ignore.json")
SEVERITY = {"FOCUS": "HIGH", "MOTION": "HIGH", "PILL": "MED", "RADIUS": "MED", "HARDCODED_COLOR": "MED",
            "GRADIENT": "LOW", "EMOJI": "LOW", "FILLER_COPY": "LOW"}
IGNORE_COMMENT = re.compile(r"roast-ignore(?::\s*([A-Z_,\s]+))?")
SUFFIXES = {".css", ".scss", ".js", ".jsx", ".ts", ".tsx", ".html", ".vue", ".svelte", ".json"}
SKIP = {"node_modules", ".git", "dist", "build", "out", ".next", "coverage", ".toolkit", "graphify-out"}
FIXES = {
    "PILL": "use a small radius; keep full round for dots and avatars",
    "RADIUS": "move to a value on your radius scale",
    "GRADIENT": "use a flat color from your tokens",
    "EMOJI": "use an icon from your icon set, or no icon",
    "FILLER_COPY": "say plainly what the thing does",
    "HARDCODED_COLOR": "name it as a token and use the token",
    "FOCUS": "style :focus-visible so keyboard users can see where they are",
    "MOTION": "add a prefers-reduced-motion rule for this file's animation",
}
PILL = re.compile(r"border-?radius\s*:\s*['\"]?(?:999+\d*px|100vm?ax|9999)|\brounded-full\b|border-?radius\s*:\s*['\"]?50%", re.IGNORECASE)
ROUND_OK = re.compile(r"dot|avatar|spinner|radio", re.IGNORECASE)
RADIUS = re.compile(r"border-?radius\s*:\s*['\"]?(\d+(?:\.\d+)?)(?:px)?\b", re.IGNORECASE)
GRADIENT = re.compile(r"\b(?:repeating-)?(?:linear|radial|conic)-gradient\s*\(|\bbg-(?:gradient|linear)-to-[a-z]+\b", re.IGNORECASE)
EMOJI = re.compile(r"[\U0001F300-\U0001FAFF\U0001F1E6-\U0001F1FF☀-⛿✅✨❌❗❤⭐]")
FILLER = re.compile(
    r"\b(?:supercharge|unleash\s+(?:your|the)|level\s+up\s+your|game[\s-]changer|revolutionary|effortless(?:ly)?|"
    r"seamless(?:ly)?|unlock\s+(?:the\s+power|your\s+potential)|elevate\s+your|streamline\s+your|cutting[\s-]edge|"
    r"next[\s-]gen(?:eration)?|ai[\s-]powered|skyrocket|10x\s+your|transform\s+your\s+workflow|delve)\b", re.IGNORECASE)
COLOR = re.compile(r"(?<![\w/&])#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3})\b|\b(?:rgba?|hsla?|oklch)\s*\(", re.IGNORECASE)
TOKEN = re.compile(r"(?:--|\$)[\w-]+\s*:[^;}]*")  # a token definition may hold a raw color
NO_OUTLINE = re.compile(r"outline\s*:\s*['\"]?(?:none|0)\b|\boutline-none\b", re.IGNORECASE)
MOTION = re.compile(r"^\s*(?:animation|animation-name)\s*:(?!\s*none)|behavior\s*:\s*['\"]smooth['\"]|scroll-behavior\s*:\s*smooth", re.IGNORECASE)


def sources(folders: list[str]):
    for folder in folders:
        for path in sorted(Path(folder).rglob("*")):
            if path.is_file() and path.suffix in SUFFIXES and not SKIP.intersection(path.parts):
                # JSON is read only when it holds interface text.
                if path.suffix != ".json" or {"messages", "locales", "i18n", "lang"}.intersection(path.parts):
                    yield path


def ignored_by_comment(lines: list[str], index: int, rule: str) -> bool:
    for line in lines[max(0, index - 1):index + 1]:
        found = IGNORE_COMMENT.search(line)
        if found and (not found[1] or rule in {name.strip() for name in found[1].split(",")}):
            return True
    return False


def ignored_by_config(config: dict, path: Path, rule: str) -> bool:
    name = path.as_posix()
    return any(fnmatch(name, g) for g in config.get("files", [])) or any(fnmatch(name, g) for g in config.get("rules", {}).get(rule, []))


def scan(path: Path, radii: set[float]):
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for rule, number, line in raw_scan(path, radii):
        if not ignored_by_comment(lines, number - 1, rule):
            yield rule, number, line


def raw_scan(path: Path, radii: set[float]):
    text = path.read_text(encoding="utf-8", errors="replace")
    reduced = re.search(r"prefers-reduced-motion|prefersReducedMotion|motion-(?:reduce|safe)", text)
    visible = re.search(r"focus-visible|:focus\b|focus:", text)
    selector = ""
    for number, line in enumerate(text.splitlines(), 1):
        if "{" in line:
            selector = line
        if PILL.search(line) and not ROUND_OK.search(selector + line):
            yield "PILL", number, line
        if radii and (found := RADIUS.search(line)) and float(found[1]) not in radii | {0.0, 50.0} and float(found[1]) < 999:
            yield "RADIUS", number, line
        for rule, pattern in (("GRADIENT", GRADIENT), ("EMOJI", EMOJI), ("FILLER_COPY", FILLER)):
            if pattern.search(line):
                yield rule, number, line
        if path.suffix != ".json" and COLOR.search(TOKEN.sub("", line)):
            yield "HARDCODED_COLOR", number, line
        if NO_OUTLINE.search(line) and not visible:
            yield "FOCUS", number, line
        if MOTION.search(line) and not reduced:
            yield "MOTION", number, line


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folders", nargs="+")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--update", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")
    missing = [folder for folder in args.folders if not Path(folder).is_dir()]
    if missing:
        print(f"Status: fail: no such folder: {', '.join(missing)}")
        return 1
    radii = {float(v) for v in json.loads(CONFIG.read_text(encoding="utf-8"))["radii"]} if CONFIG.is_file() else set()
    config = json.loads(IGNORE.read_text(encoding="utf-8")) if IGNORE.is_file() else {}
    found = [(rule, path, number, line) for path in sources(args.folders) for rule, number, line in scan(path, radii)
             if not ignored_by_config(config, path, rule)]
    counts = Counter(rule for rule, *_ in found)
    allowed = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.is_file() else None
    worse = [rule for rule in FIXES if allowed is not None and counts[rule] > allowed.get(rule, 0)]
    for rule, path, number, line in found:
        if args.list or allowed is None or rule in worse:
            print(f"{SEVERITY[rule]}\t{rule}\t{path}:{number}\t{line.strip()[:60]}")
    for rule in FIXES:
        if counts[rule]:
            print(f"{rule} ({SEVERITY[rule]}): {counts[rule]}  fix: {FIXES[rule]}")
    if worse:
        print(f"Status: fail: more {', '.join(worse)} than before")
        return 1
    if args.update or allowed is None:
        BASELINE.parent.mkdir(exist_ok=True)
        BASELINE.write_text(json.dumps({rule: counts[rule] for rule in FIXES}, indent=2) + "\n", encoding="utf-8")
    print(f"Status: pass: {len(found)} known findings")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
