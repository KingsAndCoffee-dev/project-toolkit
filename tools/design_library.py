#!/usr/bin/env python3
"""DESIGN LIBRARY: your taste profile and one design profile per project, ready for an AI to use without reading everything.

CONTACTS: nothing. It reads files in the design-library folder and any HTML you point it at.

    python3 tools/design_library.py list                    projects, what each profile costs to load, open questions
    python3 tools/design_library.py brief PROJECT            the taste rules plus that one project's profile (what an AI should read)
    python3 tools/design_library.py layout PROJECT           layout and placement rules from a project's profile, plus its wireframes
    python3 tools/design_library.py outline FILE.html        a wireframe of any page: its sections, in order, with what each holds
    python3 tools/design_library.py similar FILE.html         which project's layout a page is closest to
    python3 tools/design_library.py check [--root FOLDER]    dead paths, outside web addresses, unverified claims, mixed palettes

Where the library lives: $TOOLKIT_DESIGN, else design-library/ in the toolkit's folder.
Everything here is advice for an AI and a person. A person approves changes to the profiles. Stdlib only.
"""

from __future__ import annotations

import argparse
import html.parser
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEX = re.compile(r"(?<![\w&/])#([0-9a-fA-F]{6})\b")
LAYOUT_HEADS = re.compile(r"layout|placement|nav|grid|spacing|responsive|component|poster|wireframe|pattern", re.IGNORECASE)
OPEN_LINE = re.compile(r"unverified|open question|open items?|gaps and inconsistencies|not yet verified|needs? (a )?person|todo", re.IGNORECASE)
EXTERNAL = re.compile(r"(?:/workspace|~/Developer)/[A-Za-z0-9_./-]+")
PATH_REF = re.compile(r"`((?:design-library|tools)/[A-Za-z0-9_./-]+)`|(?<![~/A-Za-z0-9_.-])((?:design-library|tools)/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_.-]+)*\.\w+)")
SOURCES = "EXTERNAL-SOURCES.md"
TASTE_STANDARDS = ("taste.md", "anti-slop.md", "glow-and-motion.md", "ui-rules.md")


def library_dir() -> Path | None:
    for candidate in (os.environ.get("TOOLKIT_DESIGN"), HERE.parent / "design-library"):
        if candidate and (Path(candidate) / "profiles").is_dir():
            return Path(candidate)
    return None


def projects(lib: Path) -> list[str]:
    return sorted(p.name for p in (lib / "profiles").iterdir() if (p / "PROFILE.md").is_file())


def tokens(text: str) -> int:
    return len(text) // 4


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def read_taste(lib: Path) -> str:
    standards = lib / "standards"
    if standards.is_dir():
        parts = [read(standards / name).strip() for name in TASTE_STANDARDS]
        joined = "\n\n".join(p for p in parts if p)
        if joined:
            return joined
    return read(lib / "TASTE-PROFILE.md") or read(lib / "STEPHEN-TASTE-PROFILE.md")


def find_project(lib: Path, name: str) -> str | None:
    """Exact name first, then a unique substring ("acme" finds acme-web)."""
    wanted = name.lower().replace(" ", "-")
    names = projects(lib)
    if wanted in names:
        return wanted
    hits = [n for n in names if wanted in n]
    return hits[0] if len(hits) == 1 else None


def palette(text: str) -> set[str]:
    return {m.upper() for m in HEX.findall(text)}


def sections(text: str) -> list[tuple[str, str]]:
    parts, head, body = [], "", []
    for line in text.splitlines():
        if line.startswith("#"):
            parts.append((head, "\n".join(body)))
            head, body = line.lstrip("# ").strip(), []
        else:
            body.append(line)
    parts.append((head, "\n".join(body)))
    return [(h, b) for h, b in parts if h]


def hand_written(text: str) -> str:
    """The profile without the auto-written scan block, which belongs to design_scan.py, not to the rules."""
    return text.split("<!-- design-scan:start -->")[0]


# ---- wireframes ----------------------------------------------------------------------------------------------------

class Outline(html.parser.HTMLParser):
    """Collects the page's structure: landmarks and sections in order, with headings, buttons and links inside each."""
    BLOCKS = {"header", "nav", "main", "section", "footer", "aside", "form", "article", "dialog"}
    SKIP = {"script", "style", "noscript", "svg", "template"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[dict] = []
        self.rows: list[dict] = []
        self.skip = 0
        self.text_into: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list) -> None:
        a = dict(attrs)
        if tag in self.SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in self.BLOCKS:
            label = a.get("id") or (a.get("class") or "").split(" ")[0]
            row = {"tag": tag, "label": label, "depth": len(self.stack), "heads": [], "buttons": [], "links": 0, "inputs": 0, "images": 0}
            self.stack.append(row)
            self.rows.append(row)
        elif self.stack:
            cur = self.stack[-1]
            if tag in ("h1", "h2", "h3"):
                self.text_into = []
                self._kind = "heads"
            elif tag == "button" or (tag == "a" and "btn" in (a.get("class") or "")):
                self.text_into = []
                self._kind = "buttons"
            elif tag == "a":
                cur["links"] += 1
            elif tag in ("input", "select", "textarea"):
                cur["inputs"] += 1
            elif tag in ("img", "video", "picture", "canvas"):
                cur["images"] += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if self.text_into is not None and tag in ("h1", "h2", "h3", "button", "a"):
            text = " ".join("".join(self.text_into).split())
            if text and self.stack:
                bucket = self.stack[-1][self._kind]
                if text not in bucket and len(bucket) < 6:
                    bucket.append(text[:60])
            self.text_into = None
        if tag in self.BLOCKS and self.stack:
            self.stack.pop()

    def handle_data(self, data: str) -> None:
        if self.text_into is not None and not self.skip:
            self.text_into.append(data)


def outline(path: Path) -> str:
    parser = Outline()
    parser.feed(read(path))
    lines = [f"Wireframe of {path.name} (top to bottom; nesting shows what sits inside what)"]
    for row in parser.rows:
        pad = "  " * min(row["depth"], 3)
        name = f"<{row['tag']}>" + (f" {row['label']}" if row["label"] else "")
        bits = []
        if row["heads"]:
            bits.append("headings: " + " | ".join(row["heads"]))
        if row["buttons"]:
            bits.append("buttons: " + " | ".join(row["buttons"]))
        for key, word in (("links", "links"), ("inputs", "fields"), ("images", "media")):
            if row[key]:
                bits.append(f"{row[key]} {word}")
        lines.append(f"{pad}[{name}] " + "; ".join(bits))
    if len(lines) == 1:
        lines.append("  (no sections found: this page has no header, nav, main, section, footer, aside or form)")
    return "\n".join(lines)


def shape(path: Path) -> dict[str, int]:
    """A page's layout reduced to counts, so two pages can be compared."""
    parser = Outline()
    parser.feed(read(path))
    out: dict[str, int] = {}
    for row in parser.rows:
        out[row["tag"]] = out.get(row["tag"], 0) + 1
        out["buttons"] = out.get("buttons", 0) + len(row["buttons"])
        out["fields"] = out.get("fields", 0) + row["inputs"]
        out["media"] = out.get("media", 0) + row["images"]
    return out


# ---- commands --------------------------------------------------------------------------------------------------------

def need_lib() -> Path:
    lib = library_dir()
    if lib is None:
        print("Status: fail: no design library found. Put one at design-library/ or set TOOLKIT_DESIGN to its folder.")
        raise SystemExit(1)
    return lib


def cmd_list(lib: Path) -> int:
    taste = read_taste(lib)
    print(f"Taste rules (every project): ~{tokens(taste)} tokens")
    for name in projects(lib):
        text = hand_written(read(lib / "profiles" / name / "PROFILE.md"))
        opens = sum(1 for line in text.splitlines() if OPEN_LINE.search(line))
        print(f"  {name:<22} ~{tokens(text):>5} tokens   {len(palette(text)):>2} colours   {opens} open question(s)")
    print("An AI should load the taste rules plus ONE project profile: python3 tools/design_library.py brief PROJECT")
    print(f"Status: pass: {len(projects(lib))} project profile(s)")
    return 0


def cmd_brief(lib: Path, name: str) -> int:
    project = find_project(lib, name)
    if not project:
        print(f"Status: fail: no profile called {name!r}. Known: {', '.join(projects(lib))}")
        return 1
    taste, prof = read_taste(lib), hand_written(read(lib / "profiles" / project / "PROFILE.md"))
    others = [n for n in projects(lib) if n != project]
    print(f"# Design brief: {project}\nUse the colours and fonts of THIS project's profile only. Never borrow from: {', '.join(others)}.\n")
    print("## Taste rules (all projects)\n" + taste.strip() + "\n\n## Project profile\n" + prof.strip())
    print(f"\n(~{tokens(taste) + tokens(prof)} tokens)")
    return 0


def cmd_layout(lib: Path, name: str) -> int:
    project = find_project(lib, name)
    if not project:
        print(f"Status: fail: no profile called {name!r}. Known: {', '.join(projects(lib))}")
        return 1
    folder = lib / "profiles" / project
    found = [(h, b) for h, b in sections(hand_written(read(folder / "PROFILE.md"))) if LAYOUT_HEADS.search(h) and b.strip()]
    print(f"# Layout and placement: {project}")
    for head, body in found:
        print(f"\n## {head}\n{body.strip()}")
    wire = read(folder / "WIREFRAMES.md")
    if wire:
        print("\n# Wireframes\n" + wire.strip())
    refs = read(folder / "REFERENCES.md")
    if refs:
        print("\n" + refs.strip())
    specs = sorted((folder / "specs").glob("*.json")) if (folder / "specs").is_dir() else []
    if specs:
        print("\n# Element maps (exact positions, sizes and styles behind the screenshots)")
        for s in specs:
            print(f"- {s.relative_to(lib.parent).as_posix()}  ->  python3 tools/design_spec.py summary {s.relative_to(lib.parent).as_posix()}")
        print("To check a build: node tools/element_map.cjs YOUR.html --width 1440 --out built.json; python3 tools/design_spec.py compare built.json REFERENCE.json")
    if not found and not wire and not refs and not specs:
        print("(this profile has no layout section yet)")
    print(f"\nStatus: pass: {len(found)} layout section(s)" + (", with wireframes" if wire else "") + (", with reference designs" if refs else "") + (f", {len(specs)} element map(s)" if specs else ""))
    return 0


def cmd_outline(path: Path) -> int:
    if not path.is_file():
        print(f"Status: fail: {path} is not a file")
        return 1
    print(outline(path))
    print("Status: pass")
    return 0


def cmd_similar(lib: Path, path: Path) -> int:
    if not path.is_file():
        print(f"Status: fail: {path} is not a file")
        return 1
    mine = shape(path)
    scored = []
    for name in projects(lib):
        wire = lib / "profiles" / name / "WIREFRAMES.md"
        text = read(wire)
        if not text:
            continue
        counts: dict[str, int] = {}
        for tag in re.findall(r"\[<(\w+)>", text):
            counts[tag] = counts.get(tag, 0) + 1
        keys = set(mine) | set(counts)
        gap = sum(abs(mine.get(k, 0) - counts.get(k, 0)) for k in keys)
        scored.append((gap, name))
    if not scored:
        print("Status: miss: no project has wireframes yet. Make some with: design_library.py outline PAGE.html > design-library/profiles/NAME/WIREFRAMES.md")
        return 1
    for gap, name in sorted(scored):
        print(f"{name:<22} difference {gap}")
    print("Status: pass: lower difference means a closer layout")
    return 0


def check(lib: Path, root: Path | None) -> list[tuple[str, str]]:
    """Problems as (level, text). Levels: bad (wrong now), warn (a person should look)."""
    out: list[tuple[str, str]] = []
    known_outside = read(lib / SOURCES)
    known_open = read(lib / "OPEN-ITEMS.md")  # a file named there has had its unverified claims recorded for a person
    for md in sorted(lib.rglob("*.md")):
        rel_parts = set(md.relative_to(lib).parts)
        if {".toolkit", "box-import", ".git", "graphify-out"} & rel_parts:
            continue
        rel = md.relative_to(lib).as_posix()
        text = read(md)
        for m in PATH_REF.finditer(text):
            ref = (m[1] or m[2]).rstrip(".,)")
            if ref.startswith("tools/"):
                exists = (lib.parent / ref).exists() or (HERE.parent / ref).exists()
            else:
                exists = (lib / ref.removeprefix("design-library/")).exists()
            if not exists and ref not in known_outside:
                out.append(("bad", f"{rel}: points at {ref}, which is not in the library"))
        if md.name != SOURCES:
            for ref in sorted(set(EXTERNAL.findall(text))):
                ref = ref.rstrip(".,)`")
                if ref not in known_outside:
                    out.append(("warn", f"{rel}: points at {ref}, outside the library and not listed in {SOURCES}"))
        for n, line in enumerate(hand_written(text).splitlines(), 1):
            if "unverified" in line.lower() and md.name not in ("README.md", SOURCES, "OPEN-ITEMS.md") and rel not in known_open:
                out.append(("warn", f"{rel}:{n}: unverified claim: {line.strip()[:110]}"))
    # one project's colours must not leak into another's
    own = {n: palette(hand_written(read(lib / "profiles" / n / "PROFILE.md"))) for n in projects(lib)}
    if root:
        name = find_project(lib, root.resolve().name)
        if name:
            used: dict[str, int] = {}
            for f in root.rglob("*"):
                if f.suffix in (".css", ".html", ".tsx", ".jsx", ".vue", ".svelte") and not {"node_modules", ".git"} & set(f.parts):
                    for c in palette(read(f)):
                        used[c] = used.get(c, 0) + 1
            for other, colours in own.items():
                if other == name:
                    continue
                borrowed = sorted(c for c in used if c in colours and c not in own[name])
                if borrowed:
                    out.append(("warn", f"{name}: uses {', '.join('#' + c for c in borrowed[:5])} from the {other} profile, and not from its own"))
    return out


def cmd_check(lib: Path, root: Path | None) -> int:
    problems = check(lib, root)
    for level, text in problems:
        print(f"{level.upper():<5} {text}")
    bad = sum(1 for level, _ in problems if level == "bad")
    print(f"Status: {'fail' if bad else 'pass'}: {bad} wrong, {len(problems) - bad} to look at")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    for name in ("brief", "layout"):
        sub.add_parser(name).add_argument("project")
    for name in ("outline", "similar"):
        sub.add_parser(name).add_argument("file", type=Path)
    chk = sub.add_parser("check")
    chk.add_argument("--root", type=Path)
    chk.add_argument("--optional", action="store_true", help="Pass if no design library is configured")
    args = parser.parse_args(argv)
    if args.cmd == "outline":
        return cmd_outline(args.file)
    if args.cmd == "check" and getattr(args, "optional", False):
        lib = library_dir()
        if lib is None:
            print("Status: pass: no design library configured (skipped)")
            return 0
        return cmd_check(lib, args.root)
    lib = need_lib()
    if args.cmd == "list":
        return cmd_list(lib)
    if args.cmd == "brief":
        return cmd_brief(lib, args.project)
    if args.cmd == "layout":
        return cmd_layout(lib, args.project)
    if args.cmd == "similar":
        return cmd_similar(lib, args.file)
    return cmd_check(lib, args.root)


if __name__ == "__main__":
    raise SystemExit(main())
