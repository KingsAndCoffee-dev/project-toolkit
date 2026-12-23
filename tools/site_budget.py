#!/usr/bin/env python3
"""SITE WEIGHT CHECK: measures a built web page against a phone-connection budget, from the files (no browser, no network).

CONTACTS: nothing. Reads the folder you name. Never runs a script or loads a URL.

  site_budget.py DIR                    every .html page under DIR
  site_budget.py DIR --page index.html  one page
  site_budget.py DIR --budget my.json   your own numbers (any of the keys below)

Default numbers are a typical phone budget:
  first_screen_kb 500   everything the page loads up front (an upper bound: it also counts images further down unless they say loading="lazy")
  js_gz_kb 60           JavaScript, compressed (motion libraries included)
  hero_image_kb 150     the biggest single picture
  pinned_max 2          scroll-pinned sections (counted from "pin:" in scripts and position: sticky in styles)
It also flags: scripts loaded from another website (bundle them), fonts with no font-display, no reduced-motion rule, video files, WebGL.
Lighthouse timings (LCP, INP, CLS) need a real browser run; this check does not measure them.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zlib
from pathlib import Path
from urllib.parse import unquote, urlparse

DEFAULT = {"first_screen_kb": 500, "js_gz_kb": 60, "hero_image_kb": 150, "pinned_max": 2}
TEXT = {".html", ".css", ".js", ".mjs", ".svg", ".json"}
RASTER = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif"}
VIDEO = {".mp4", ".webm", ".mov"}
ATTR = re.compile(r"""<(script|link|img|source|video|iframe)\b([^>]*)>""", re.IGNORECASE | re.DOTALL)
URL_IN_CSS = re.compile(r"""url\(\s*['"]?([^'")]+)""", re.IGNORECASE)
SKIP = {"node_modules", ".git", ".toolkit"}


def kb(n: float) -> str:
    return f"{n / 1000:.0f} KB"


def gz(data: bytes) -> int:
    return len(zlib.compress(data, 6))


def attr(tag: str, name: str) -> str | None:
    m = re.search(r"""\b""" + name + r"""\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", tag, re.IGNORECASE)
    return (m.group(1) or m.group(2) or m.group(3)) if m else None


def local(ref: str, page: Path, root: Path) -> Path | None:
    if not ref or ref.startswith(("data:", "#", "mailto:", "tel:", "javascript:")) or re.match(r"[a-z][a-z0-9+.-]*:|//", ref, re.IGNORECASE):
        return None
    clean = unquote(urlparse(ref).path)
    path = (root / clean.lstrip("/")) if clean.startswith("/") else (page.parent / clean)
    try:
        path = path.resolve()
        path.relative_to(root.resolve())
    except (ValueError, OSError):
        return None
    return path if path.is_file() else None


def weight(path: Path) -> int:
    data = path.read_bytes()
    return gz(data) if path.suffix.lower() in TEXT else len(data)


def audit_page(page: Path, root: Path, budget: dict) -> dict:
    html = page.read_text(encoding="utf-8", errors="replace")
    files: dict[Path, str] = {page: "page"}
    external, lazy, notes_video, webgl = [], set(), [], False
    css_texts = [(page, "".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.IGNORECASE | re.DOTALL)))]
    for kind, tag in ((m.group(1).lower(), m.group(2)) for m in ATTR.finditer(html)):
        ref = attr(tag, "src") or (attr(tag, "href") if kind == "link" else None) or attr(tag, "poster")
        if kind == "link" and not re.search(r"stylesheet|preload|icon", attr(tag, "rel") or "", re.IGNORECASE):
            ref = None
        if ref and re.match(r"(https?:)?//", ref, re.IGNORECASE) and kind in ("script", "link"):
            external.append(ref[:80])
        target = local(ref or "", page, root)
        if target:
            files[target] = kind
            if (attr(tag, "loading") or "").lower() == "lazy":
                lazy.add(target)
        for part in (attr(tag, "srcset") or "").split(","):
            t = local(part.strip().split(" ")[0], page, root)
            if t:
                files[t] = "img"
                if (attr(tag, "loading") or "").lower() == "lazy":
                    lazy.add(t)
    for p in list(files):
        if p.suffix.lower() == ".css":
            css_texts.append((p, p.read_text(encoding="utf-8", errors="replace")))
    for owner, css in css_texts:
        for ref in URL_IN_CSS.findall(css):
            t = local(ref.strip(), owner, root)
            if t and t not in files:
                files[t] = "css-asset"
    scripts = [p for p, k in files.items() if p.suffix.lower() in (".js", ".mjs")]
    js_text = "".join(p.read_text(encoding="utf-8", errors="replace") for p in scripts) + "".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.IGNORECASE | re.DOTALL))
    css_all = "".join(c for _, c in css_texts)
    webgl = bool(re.search(r"getContext\(\s*['\"](?:experimental-)?webgl|three(?:\.min)?\.js|THREE\.", js_text))
    pins = len(re.findall(r"\bpin\s*:\s*(?:true|['\"\[#.\w])", js_text)) + len(re.findall(r"position\s*:\s*sticky", css_all))
    no_font_display = [m for m in re.findall(r"@font-face\s*\{([^}]*)\}", css_all, re.IGNORECASE | re.DOTALL) if "font-display" not in m]
    first, js_total, biggest = 0, 0, ("", 0)
    for p in files:
        w = weight(p)
        if p.suffix.lower() in VIDEO:
            notes_video.append(p.name)
            continue
        if p not in lazy:
            first += w
        if p.suffix.lower() in (".js", ".mjs"):
            js_total += w
        if p.suffix.lower() in RASTER and w > biggest[1]:
            biggest = (p.name, w)
    problems, warns = [], []
    if first > budget["first_screen_kb"] * 1000:
        problems.append(f"The page loads about {kb(first)} up front; the budget is {budget['first_screen_kb']} KB. Shrink the biggest images first (it counts images below the first screen unless they say loading=\"lazy\").")
    if js_total > budget["js_gz_kb"] * 1000:
        problems.append(f"JavaScript is {kb(js_total)} compressed; the budget is {budget['js_gz_kb']} KB. Drop what the page does not use.")
    if biggest[1] > budget["hero_image_kb"] * 1000:
        problems.append(f"The biggest picture, {biggest[0]}, is {kb(biggest[1])}; the budget for one hero picture is {budget['hero_image_kb']} KB. Export a scaled WebP copy (scale only; never crop or recolor a logo).")
    if pins > budget["pinned_max"]:
        warns.append(f"About {pins} pinned/sticky sections found; the plan allows {budget['pinned_max']}.")
    if external:
        warns.append("Loads code from another website (" + ", ".join(external[:3]) + "). Bundle it into the site so it works offline and cannot change under you.")
    if no_font_display:
        warns.append(f"{len(no_font_display)} font(s) have no font-display; add font-display: swap so text shows right away.")
    if not re.search(r"prefers-reduced-motion", css_all + js_text):
        warns.append("No reduced-motion rule found. Visitors who ask for less motion should see everything without animation.")
    if notes_video:
        warns.append("Video files (" + ", ".join(notes_video[:3]) + ") are not counted in the weight. Do not autoplay them on a phone connection.")
    if webgl:
        warns.append("WebGL or three.js found. The booking path must work without it.")
    return {"page": str(page.relative_to(root)), "first_screen_bytes": first, "js_gz_bytes": js_total, "biggest_image": biggest, "pinned": pins,
            "problems": problems, "warnings": warns, "files": len(files)}


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dir", type=Path)
    parser.add_argument("--page")
    parser.add_argument("--budget", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    root = args.dir.resolve()
    if not root.is_dir():
        print(f"Status: fail: {args.dir} is not a folder")
        return 2
    budget = dict(DEFAULT)
    if args.budget:
        try:
            extra = json.loads(args.budget.read_text(encoding="utf-8"))
            budget.update({k: v for k, v in extra.items() if k in DEFAULT and isinstance(v, (int, float))})
        except (OSError, ValueError):
            print("Status: fail: the budget file could not be read")
            return 2
    pages = [root / args.page] if args.page else sorted(p for p in root.rglob("*.html") if not SKIP & set(p.relative_to(root).parts))[:50]
    rows = [audit_page(p, root, budget) for p in pages if p.is_file()]
    if args.json:
        print(json.dumps(rows, indent=1))
        return 1 if any(r["problems"] for r in rows) else 0
    if not rows:
        print("No .html pages found.")
        return 0
    for r in rows:
        mark = "FAIL" if r["problems"] else "warn" if r["warnings"] else "ok"
        print(f"[{mark}] {r['page']}: {kb(r['first_screen_bytes'])} up front, JavaScript {kb(r['js_gz_bytes'])}, biggest picture {kb(r['biggest_image'][1])}")
        for line in r["problems"] + r["warnings"]:
            print("    - " + line)
    print("Budget: " + ", ".join(f"{k} {v}" for k, v in budget.items()) + ". Timings (LCP, INP, CLS) need a real browser run.")
    bad = sum(1 for r in rows if r["problems"])
    print(f"Status: {'fail' if bad else 'pass'}: {bad} page(s) over budget of {len(rows)}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
