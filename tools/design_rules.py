#!/usr/bin/env python3
"""Static design-rule check for CSS/TS/TSX source (radius ladder, hard-coded colours,
gradients, emoji, marketing filler, fonts, native checkboxes, reduced motion).

Adapted from a project-specific design checker. Differences:
you pass the folders to scan, the baseline file is yours, and the allowed fonts can
be changed with --font. It reads text only and never runs anything it scans.

  python3 tools/design_rules.py web/app web/components --baseline .toolkit/design-baseline.json
  python3 tools/design_rules.py src --list
  python3 tools/design_rules.py src --baseline B.json --update   # lowers only; a person raises by hand

Rules it cannot check from source (card-boxing, orphan words, focus rings, nav fill,
narrow layouts) are not covered here
and are looked at by eye or with tools/ui_render.cjs.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RULES = ("RADIUS", "HARDCODED_COLOR", "GRADIENT", "EMOJI", "MARKETING_COPY", "FONT", "NATIVE_CHECKBOX", "REDUCED_MOTION")
OK_RADII = {0.0, 4.0, 6.0, 8.0, 10.0, 12.0, 16.0}
OK_FONTS = {"outfit", "mona sans", "sans-serif", "serif", "monospace", "system-ui", "ui-sans-serif", "ui-serif", "ui-monospace", "inherit", "initial", "unset"}
CSS_CMT = re.compile(r"/\*[\s\S]*?\*/")
TS_STRIP = re.compile(r'("(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|`(?:\\.|[^`\\])*`)|/\*[\s\S]*?\*/|//[^\n]*')
COLOR_RE = re.compile(r"(?<![\w/&])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})\b|\b(?:rgba?|hsla?)\s*\(")
GRAD_RE = re.compile(r"\b(?:repeating-)?(?:linear|radial|conic)-gradient\s*\(|\bbg-gradient-to-[a-z]+\b", re.IGNORECASE)
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\U0001F1E6-\U0001F1FF\u2600-\u26FF\u2702-\u2705\u2708-\u270D\u2728\u2744\u274C\u274E\u2753-\u2755\u2757\u2764\u2B50\u2B55]|.\uFE0F")
SLOP_RE = re.compile(r"\b(?:supercharge|unleash\s+(?:your|the)|level\s+up\s+your|game[\s-]changer|revolutionary|effortless(?:ly)?|seamlessly|unlock\s+(?:the\s+power|your\s+potential)|elevate\s+your|streamline\s+your|cutting[\s-]edge|next[\s-]gen(?:eration)?|ai[\s-]powered|skyrocket|10x\s+your|transform\s+your\s+workflow|potencia\s+tu|sin\s+esfuerzo|revolucionari[oa]|impulsado\s+por\s+ia)\b", re.IGNORECASE)
DOT_RE = re.compile(r"dot|avatar", re.IGNORECASE)
RAD_PROP = re.compile(r"^border(?:-(?:top|bottom)-(?:left|right))?-radius$")
TS_RAD = re.compile(r"\bborder(?:Top|Bottom)?(?:Left|Right)?Radius\s*:\s*(?:(\d+(?:\.\d+)?)|['\"]([^'\"]+)['\"])")
TW_RAD = re.compile(r"\brounded-(full|pill|\[[^\]]+\])\b")
TS_FONT = re.compile(r"\bfontFamily\s*:\s*['\"]([^'\"]+)['\"]")
NATIVE_CB = re.compile(r"<input\b[^>]*\btype\s*=\s*(?:\{\s*)?['\"]checkbox['\"]", re.DOTALL)
JS_ANIM = re.compile(r"\bbehavior\s*:\s*['\"]smooth['\"]|\.animate\s*\(")

def check_radii(val: str, ctx: str, rel: str, ln: int, out: list[tuple[str, str, int, str]]) -> None:
    cleaned = re.sub(r"!important\b", "", re.sub(r"calc\([^)]*VAR[^)]*\)", "", re.sub(r"var\([^)]*\)", "VAR", val)), flags=re.IGNORECASE)
    for tok in re.split(r"[\s/]+", cleaned.strip()):
        if not tok or tok in {"0", "0px", "VAR", "inherit", "initial", "unset", "none"}:
            continue
        if tok == "50%":
            if not DOT_RE.search(ctx):
                out.append(("RADIUS", rel, ln, f"50% outside dot/avatar ({ctx.strip()[:40]})")); return
        elif (m := re.fullmatch(r"(\d+(?:\.\d+)?)px", tok)):
            v = float(m.group(1))
            if v >= 999 or v not in OK_RADII:
                out.append(("RADIUS", rel, ln, f"{'pill' if v >= 999 else 'off-ladder'} {tok}")); return
        else:
            out.append(("RADIUS", rel, ln, f"non-ladder {tok}")); return

def check_fonts(val: str, rel: str, ln: int, out: list[tuple[str, str, int, str]]) -> None:
    val = re.sub(r"!important\b", "", val, flags=re.IGNORECASE).strip()
    if val.startswith("var("):
        return
    for fam in (p.strip().strip("\"'") for p in val.split(",")):
        if fam and not fam.startswith("var(") and fam.lower() not in OK_FONTS:
            out.append(("FONT", rel, ln, f"disallowed font {fam!r}")); return

def scan_css(path: Path, rel: str, out: list[tuple[str, str, int, str]]) -> None:
    src = CSS_CMT.sub(lambda m: "\n" * m.group(0).count("\n"), path.read_text("utf-8", errors="replace"))
    stack: list[tuple[str, str]] = []
    rm_cls, anim, buf = set(), [], []
    start, i, n = 0, 0, len(src)
    while i < n:
        ch = src[i]
        if ch in "\"'":
            j = i + 1
            while j < n and src[j] != ch:
                j += 2 if src[j] == "\\" else 1
            buf.append(src[i : j + 1]); i = j + 1; continue
        if ch == "{":
            hdr = " ".join("".join(buf).split()); low = hdr.lower()
            kind = ("rm" if low.startswith("@media") and "prefers-reduced-motion" in low and "reduce" in low
                    else "kf" if low.startswith(("@keyframes", "@-webkit-keyframes"))
                    else "tok" if ":root" in low or low.startswith("@theme")
                    else "at" if low.startswith("@") else "rule")
            stack.append((kind, hdr))
            if kind == "rule" and any(k == "rm" for k, _ in stack):
                rm_cls.update(re.findall(r"\.[A-Za-z_][\w-]*", hdr))
            buf, start = [], i + 1
        elif ch in ";}":
            decl = "".join(buf).strip()
            if ":" in decl:
                prop, val = (p.strip() for p in decl.split(":", 1))
                pl, ln = prop.lower(), src.count("\n", 0, start) + 1
                sel = next((h for k, h in reversed(stack) if k == "rule"), "")
                if RAD_PROP.match(pl): check_radii(val, sel, rel, ln, out)
                if not (prop.startswith("--") and any(k == "tok" for k, _ in stack)) and (m := COLOR_RE.search(val)):
                    out.append(("HARDCODED_COLOR", rel, ln, f"{prop}: {m.group(0)}"))
                if (m := GRAD_RE.search(val)): out.append(("GRADIENT", rel, ln, m.group(0)))
                if pl == "font-family": check_fonts(val, rel, ln, out)
                if (m := EMOJI_RE.search(val)): out.append(("EMOJI", rel, ln, repr(m.group(0))))
                if pl in ("animation", "animation-name") and val.lower().split()[:1] != ["none"] and not any(k in ("rm", "kf") for k, _ in stack):
                    anim.append((ln, sel, val))
            buf, start = [], i + 1
            if ch == "}" and stack: stack.pop()
        else:
            if not buf and ch.isspace(): start = i + 1
            else: buf.append(ch)
        i += 1
    for ln, sel, val in anim:
        cls = [c[-1] for part in sel.split(",") if (c := re.findall(r"\.[A-Za-z_][\w-]*", part))]
        if not cls or not all(c in rm_cls or any(c.startswith(r + "-") for r in rm_cls) for c in cls):
            out.append(("REDUCED_MOTION", rel, ln, f"{sel} ({val[:40]})"))

def scan_ts(path: Path, rel: str, out: list[tuple[str, str, int, str]]) -> None:
    src = TS_STRIP.sub(lambda m: m.group(1) if m.group(1) is not None else "\n" * m.group(0).count("\n"), path.read_text("utf-8", errors="replace"))
    for m in NATIVE_CB.finditer(src):
        out.append(("NATIVE_CHECKBOX", rel, src.count("\n", 0, m.start()) + 1, '<input type="checkbox">'))
    if not re.search(r"prefers-reduced-motion|prefersReducedMotion", src):
        for m in JS_ANIM.finditer(src):
            out.append(("REDUCED_MOTION", rel, src.count("\n", 0, m.start()) + 1, m.group(0)))
    for ln, line in enumerate(src.splitlines(), 1):
        for m in TS_RAD.finditer(line): check_radii(f"{m.group(1)}px" if m.group(1) else m.group(2), line, rel, ln, out)
        for m in TW_RAD.finditer(line): check_radii(m.group(1)[1:-1] if m.group(1).startswith("[") else "999px", line, rel, ln, out)
        for m in TS_FONT.finditer(line): check_fonts(m.group(1), rel, ln, out)
        if (m := COLOR_RE.search(line)): out.append(("HARDCODED_COLOR", rel, ln, m.group(0)))
        if (m := GRAD_RE.search(line)): out.append(("GRADIENT", rel, ln, m.group(0)))
        if (m := EMOJI_RE.search(line)): out.append(("EMOJI", rel, ln, repr(m.group(0))))
        if (m := SLOP_RE.search(line)): out.append(("MARKETING_COPY", rel, ln, m.group(0)))

def scan(paths, root):
    out = []
    for base in paths:
        files = sorted(base.rglob("*")) if base.is_dir() else [base]
        for p in files:
            if not p.is_file() or "node_modules" in p.parts or p.stat().st_size > 1_000_000:
                continue
            rel = p.relative_to(root).as_posix() if p.is_relative_to(root) else p.as_posix()
            if p.suffix == ".css": scan_css(p, rel, out)
            elif p.suffix in (".ts", ".tsx"): scan_ts(p, rel, out)
            elif p.suffix == ".json" and "messages" in p.parts:
                for ln, line in enumerate(p.read_text("utf-8", errors="replace").splitlines(), 1):
                    val = line.split(":", 1)[1] if ":" in line else line
                    if (x := EMOJI_RE.search(val)): out.append(("EMOJI", rel, ln, repr(x.group(0))))
                    if (x := SLOP_RE.search(val)): out.append(("MARKETING_COPY", rel, ln, x.group(0)))
    return out

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+", help="folders or files to scan")
    ap.add_argument("--baseline", help="JSON file of allowed counts per rule")
    ap.add_argument("--update", action="store_true", help="write the baseline (never raises a count)")
    ap.add_argument("--list", action="store_true", help="print every finding")
    ap.add_argument("--font", action="append", default=[], help="extra allowed font family (repeatable)")
    args = ap.parse_args(argv)
    OK_FONTS.update(f.lower() for f in args.font)
    root = Path.cwd()
    out = scan([Path(p) for p in args.paths], root)
    counts = {r: sum(1 for f in out if f[0] == r) for r in RULES}
    bpath = Path(args.baseline) if args.baseline else None
    base = json.loads(bpath.read_text("utf-8")) if bpath and bpath.is_file() else None
    raised = [r for r in RULES if base is not None and counts[r] > base.get(r, 0)]
    if args.update:
        if not bpath: print("--update needs --baseline", file=sys.stderr); return 2
        if raised: print("Refusing to raise: " + ", ".join(f"{r} {base.get(r, 0)}->{counts[r]}" for r in raised), file=sys.stderr); return 1
        bpath.parent.mkdir(parents=True, exist_ok=True)
        bpath.write_text(json.dumps(counts, indent=2, sort_keys=True) + "\n", encoding="utf-8"); base = counts
    for r, rel, ln, det in (out if args.list or base is None else [f for f in out if f[0] in raised]): print(f"{r}\t{rel}:{ln}\t{det}")
    for r in RULES: print(f"{r}\t{counts[r]}" + (f"\tbaseline={base.get(r, 0)}" if base is not None else ""))
    return 1 if raised else 0

if __name__ == "__main__": raise SystemExit(main())
