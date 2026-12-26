#!/usr/bin/env python3
"""A11Y CHECK: static HTML check for missing img alt, missing html lang, and unlabeled inputs.

    python3 tools/a11y_check.py FILE.html [FILE2.html ...]

Stdlib only.
"""
from __future__ import annotations

import argparse
import html.parser
import sys
from pathlib import Path


SKIP = {"node_modules", ".git", "dist", "build", "out", ".next", "coverage", ".toolkit", "graphify-out"}


class Audit(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.issues: list[str] = []
        self.has_lang = False
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "html" and a.get("lang"):
            self.has_lang = True
        if tag == "img" and "alt" not in a:
            self.issues.append("<img> missing alt attribute")
        if tag == "input" and a.get("type") not in ("hidden", "submit", "button"):
            if not any(k in a for k in ("aria-label", "aria-labelledby", "id")):
                self.issues.append("<input> missing id or aria-label")

def expand_html_paths(paths: list[Path]) -> list[Path]:
    out: list[Path] = []
    for p in paths:
        if p.is_dir():
            found = sorted(
                f for f in p.rglob("*.html")
                if f.is_file() and not (set(f.parts) & SKIP)
            )
            out.extend(found)
        else:
            out.append(p)
    return out


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path)
    args = ap.parse_args(argv)
    total = 0
    for p in expand_html_paths(args.files):
        aud = Audit()
        aud.feed(p.read_text(encoding="utf-8", errors="ignore"))
        if not aud.has_lang:
            aud.issues.insert(0, "<html> missing lang attribute")
        for msg in aud.issues:
            print(f"FAIL  {p}: {msg}")
        total += len(aud.issues)
    print(f"Status: {'fail' if total else 'pass'}: {total} issue(s)")
    return 1 if total else 0

if __name__ == "__main__":
    raise SystemExit(main())
