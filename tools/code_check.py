#!/usr/bin/env python3
"""CODE CHECK: free look for risky lines in code a model drafted, before you use it.

    python3 code_check.py FILE_OR_FOLDER [...]     whole files
    python3 code_check.py -  [--as py|js|html|sh]  text on standard input (a draft or a diff)
    python3 code_check.py --diff [REF]             only the lines added since REF (default HEAD), untracked files too

The rules are in code_rules.json. A match is a reason to read the line, not proof it is wrong, and a clean result
is not proof the code is safe. `code-check: ok` on a line accepts it; accepted lines are counted in the result.
Exit 1 when something was found, 2 when it could not look. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from toolbox import SECRET

RULES = Path(__file__).resolve().parent / "code_rules.json"
LANGS = {".py": "py", ".js": "js", ".mjs": "js", ".cjs": "js", ".ts": "js", ".tsx": "js", ".jsx": "js", ".vue": "js",
         ".svelte": "js", ".html": "html", ".htm": "html", ".sh": "sh", ".ps1": "sh"}
SKIP = {".git", ".stversions", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}
ACCEPT = "code-check: ok"
MAX_BYTES = 1_000_000


def rules() -> list[tuple]:
    rows = json.loads(RULES.read_text(encoding="utf-8"))["rules"]
    return [(name, set(langs.split()), why, re.compile(pattern) if pattern else SECRET) for name, langs, why, pattern in rows]


def check_lines(lines, lang: str | None, table: list[tuple]) -> tuple[list[str], int]:
    """lines: (number, text). lang None means unknown, so every rule applies."""
    # HTML files carry script, so they get the JavaScript rules too.
    langs = {"html", "js"} if lang == "html" else {lang}
    found, accepted = [], 0
    for number, text in lines:
        if text.lstrip().startswith(("#", "//")):
            hits = [r for r in table if r[0] == "hard-key" and r[3].search(text)]  # a key in a comment still leaks
        else:
            hits = [r for r in table if (lang is None or not r[1] or r[1] & langs) and r[3].search(text)]
        if not hits:
            continue
        if ACCEPT in text:
            accepted += 1
            continue
        hidden = any(r[0] == "hard-key" for r in hits)
        shown = "[line hidden: it holds a key]" if hidden else " ".join(text.split())[:140]
        found += [f"{number}: {name} - {why}: {shown}" for name, _, why, _ in hits]
    return found, accepted


def added_lines(diff: str) -> dict[str, list[tuple[int, str]]]:
    files: dict[str, list[tuple[int, str]]] = {}
    name, number, in_hunk = "?", 0, False
    for line in diff.splitlines():
        hunk = re.match(r"@@ -\S+ \+(\d+)", line)
        if hunk:
            number, in_hunk = int(hunk[1]), True
        elif line.startswith("diff --git"):
            in_hunk = False
        elif not in_hunk:
            if line.startswith("+++ "):
                name = line[4:].split("\t")[0].removeprefix("b/")
        elif line.startswith("+"):
            files.setdefault(name, []).append((number, line[1:]))
            number += 1
        elif not line.startswith(("-", "\\")):
            number += 1
    return files


def git(*args: str) -> str:
    done = subprocess.run(["git", "-c", "core.quotepath=off", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        raise OSError(done.stderr.strip() or "git failed")
    return done.stdout


def walk(path: Path):
    if path.is_file():
        yield path
        return
    for child in sorted(path.iterdir()):
        if child.is_dir() and child.name not in SKIP and not child.is_symlink():
            yield from walk(child)
        elif child.is_file() and child.suffix.lower() in LANGS:
            yield child


def file_lines(path: Path) -> list[tuple[int, str]]:
    if path.stat().st_size > MAX_BYTES:
        print(f"Note: {path} skipped (over {MAX_BYTES // 1000} KB)")
        return []
    return list(enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1))


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--diff", nargs="?", const="HEAD", metavar="REF")
    parser.add_argument("--as", dest="lang", choices=["py", "js", "html", "sh"])
    args = parser.parse_args(argv)
    if not args.paths and args.diff is None:
        parser.error("give files, - for standard input, or --diff")
    units: list[tuple[str, str | None, list]] = []  # (label, language, numbered lines)

    def from_diff(text: str) -> None:
        units.extend((n, LANGS.get(Path(n).suffix.lower()), rows) for n, rows in added_lines(text).items()
                     if Path(n).suffix.lower() in LANGS)

    try:
        if args.diff is not None:
            if args.diff.startswith("-"):
                parser.error("REF must be a commit or branch name")
            from_diff(git("diff", "--no-color", "--no-ext-diff", "--relative", args.diff, "--"))
            for name in git("ls-files", "--others", "--exclude-standard").splitlines():
                path = Path(name)
                if path.suffix.lower() in LANGS and path.is_file():
                    units.append((name, LANGS[path.suffix.lower()], file_lines(path)))
        for given in args.paths:
            if given == "-":
                text = sys.stdin.read()
                if re.search(r"^@@ -\S+ \+\d+", text, re.M) and re.search(r"^\+\+\+ ", text, re.M):
                    from_diff(text)
                else:
                    units.append(("<input>", args.lang, list(enumerate(text.splitlines(), 1))))
                continue
            root = Path(given)
            if not root.exists():
                raise OSError(f"no such file: {given}")
            units.extend((p.as_posix(), args.lang or LANGS.get(p.suffix.lower()), file_lines(p)) for p in walk(root))
    except OSError as exc:
        print(f"Status: fail: {exc}")
        return 2
    table, total, accepted = rules(), 0, 0
    for label, lang, lines in units:
        found, ok = check_lines(lines, lang, table)
        accepted += ok
        total += len(found)
        for row in found:
            print(f"{label}:{row}")
    note = f", {accepted} accepted by a `{ACCEPT}` mark" if accepted else ""
    print(f"Status: {f'fail: {total} risky line(s)' if total else 'pass'}: {len(units)} file(s) looked at{note}")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
