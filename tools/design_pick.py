#!/usr/bin/env python3
"""DESIGN PICK: point a screen task, or a new project, at one DESIGN.md from your local collection.

CONTACTS: nothing. It reads DESIGN.md files already on this computer. Stdlib only.

    python3 tools/design_pick.py list
    python3 tools/design_pick.py find dark dashboard for developers
    python3 tools/design_pick.py use linear.app --root path/to/project   (copies it in; never overwrites)

The collection folder is $DSM_DESIGNS, or designs/awesome-design-md/design-md beside the toolkit.
"""

from __future__ import annotations

import argparse
import math
import os
import re
import sys
from pathlib import Path

SCREEN_WORDS = re.compile(r"\b(design|ui|ux|layout|mockup|page|screen|landing|hero|navbar|website|web ?app|dashboard|homepage|theme|styling|css|"
                          r"new (?:project|app|site))\b", re.IGNORECASE)
# folder names that are also everyday words: they count only when written in full
PLAIN_WORDS = {"together", "linear", "cal", "arc", "base", "wise", "sentry", "notion", "warp", "ghost", "chase", "monday", "character", "sketch",
               "loom", "raycast", "mercury", "framer", "slack", "resend", "cursor", "runway"}
STOP = set("the and for with page screen design build make please new app site website project our this that from into like a an of to in on".split())


def designs_dir() -> Path | None:
    named = os.environ.get("DSM_DESIGNS")
    if named:
        return Path(named) if Path(named).is_dir() else None
    for parent in Path(__file__).resolve().parents:
        folder = parent / "designs" / "awesome-design-md" / "design-md"
        if folder.is_dir():
            return folder
    return None


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in STOP}


def catalogue(folder: Path) -> dict[str, str]:
    found = {}
    for path in sorted(folder.glob("*/DESIGN.md")):
        head = path.read_text(encoding="utf-8", errors="replace")[:4000]
        match = re.search(r'^description:\s*"?(.*?)"?\s*$', head, re.MULTILINE) or re.search(r"^## Overview\s+(.+)$", head, re.MULTILINE)
        found[path.parent.name] = match.group(1) if match else ""
    return found


def named_in(prompt: str, names) -> list[str]:
    lowered = prompt.lower()
    out = []
    for name in names:
        short = name.split(".")[0]
        # "linear" alone is a plain word, but "like Linear" or "Linear style" names the brand
        forms = [re.escape(name)] if short in PLAIN_WORDS or len(short) < 3 else [re.escape(name), re.escape(short)]
        cued = rf"(?:like|style of) {re.escape(short)}\b|\b{re.escape(short)}(?:'s)? (?:style|look|design)\b"
        if re.search(r"(?<![\w.])(?:" + "|".join(forms) + r")(?![\w])|" + cued, lowered):
            out.append(name)
    return out


def pick(prompt: str, k: int = 3) -> list[str]:
    folder = designs_dir()
    if folder is None:
        return []
    entries = catalogue(folder)
    named = named_in(prompt, entries)
    if named:
        return named[:k]
    bags = {name: words(text) for name, text in entries.items()}   # names count only through named_in
    asked = words(prompt)
    seen = {w: sum(w in bag for bag in bags.values()) for w in asked}
    scores = {name: sum(math.log(1 + len(bags) / seen[w]) for w in asked & bag) for name, bag in bags.items()}
    return [n for n in sorted(scores, key=lambda n: (-scores[n], n)) if scores[n] > 0][:k]


def note(prompt: str, root: Path) -> str | None:
    """One short line for the prompt hook, or nothing."""
    if not SCREEN_WORDS.search(prompt):
        return None
    folder = designs_dir()
    if folder is None:
        return None
    if (root / "DESIGN.md").is_file():
        return "Design: this project has its own DESIGN.md. Read it before any screen work and follow only that one."
    picked = pick(prompt)
    lead = "Design: the person's own look (animated glass, studio lighting) comes first. "
    if not picked:
        return lead + f"For layout and type ideas, {len(catalogue(folder))} guides: python3 {Path(__file__).as_posix()} find WORDS."
    listed = "; ".join(str(folder / n / "DESIGN.md") for n in picked)
    return (lead + f"Read ONE of these guides for layout and type ideas (never copy a brand's identity): {listed}. "
            f"To fix it for the project: python3 {Path(__file__).as_posix()} use NAME --root {root.as_posix()}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pick a DESIGN.md from the local collection.")
    parser.add_argument("command", choices=["list", "find", "use"])
    parser.add_argument("words", nargs="*")
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    folder = designs_dir()
    if folder is None:
        print("Status: fail: no design collection found (set DSM_DESIGNS)")
        return 1
    entries = catalogue(folder)
    if args.command == "list":
        for name, text in entries.items():
            print(f"{name}: {text[:100]}")
    elif args.command == "find":
        for name in pick(" ".join(args.words), 5):
            print(f"{name}: {folder / name / 'DESIGN.md'}")
    else:
        name = args.words[0] if args.words else ""
        target = args.root / "DESIGN.md"
        if name not in entries:
            print("Status: fail: no guide by that name; run: design_pick.py list")
            return 1
        if target.exists():
            print(f"Status: fail: {target} already exists; it was left as it is")
            return 1
        target.write_bytes((folder / name / "DESIGN.md").read_bytes())
        print(f"Copied {name} to {target}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    raise SystemExit(main())
