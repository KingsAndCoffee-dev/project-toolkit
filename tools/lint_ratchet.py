#!/usr/bin/env python3
"""Lint may only improve: fail when any rule reports more than the recorded count.

    python3 path/to/lint_ratchet.py [folder] [--update]

ESLint checks JS/TS, ruff checks Python. A linter is only required when the
folder actually has that language's files. The first run records
.toolkit/lint-baseline.json. --update records lower counts and never raises one.
Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from collections import Counter
from pathlib import Path

BASELINE = Path(".toolkit/lint-baseline.json")
SKIP_DIRS = {".git", "node_modules", "graphify-out", "__pycache__", "dist", "build",
             ".venv", "venv", ".toolkit", ".next", "coverage"}
JS_SUFFIXES = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}
PY_SUFFIXES = {".py"}


def has_files(folder: Path, suffixes: set[str]) -> bool:
    for root, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        if any(Path(n).suffix in suffixes for n in names):
            return True
    return False


def run_json(cmd: list[str], folder: Path, label: str):
    done = subprocess.run(cmd, cwd=folder, check=False, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    try:
        return json.loads(done.stdout)
    except json.JSONDecodeError:
        raise SystemExit(f"Status: fail: {label} did not run. {done.stderr.strip()[-200:]}")


def eslint_counts(folder: Path) -> Counter | None:
    """None when ESLint is not installed in that folder."""
    eslint = folder / "node_modules" / ".bin" / ("eslint.cmd" if os.name == "nt" else "eslint")
    if not eslint.is_file():
        return None
    report = run_json([str(eslint), ".", "-f", "json"], folder, "ESLint")
    return Counter(str(message["ruleId"]) for file in report for message in file["messages"])


def ruff_counts(folder: Path) -> Counter | None:
    """None when ruff is not on PATH. Keys are prefixed so they never clash with ESLint rules."""
    ruff = shutil.which("ruff")
    if not ruff:
        return None
    report = run_json([ruff, "check", ".", "--output-format", "json"], folder, "ruff")
    return Counter("ruff:" + str(item["code"]) for item in report)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", nargs="?", default=".")
    parser.add_argument("--update", action="store_true")
    args = parser.parse_args()
    folder = Path(args.folder).resolve()

    found, ran = Counter(), []
    for label, suffixes, counts in (("ESLint", JS_SUFFIXES, eslint_counts),
                                    ("ruff", PY_SUFFIXES, ruff_counts)):
        got = counts(folder)
        if got is None:
            # Only a language the folder actually uses may block the check.
            if has_files(folder, suffixes):
                print(f"Status: fail: {label} is not installed for that folder.")
                return 1
            continue
        found += got
        ran.append(label)
    if not ran:
        print("Status: pass: no JS or Python files to lint")
        return 0

    allowed = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.is_file() else None
    worse = [f"{rule}: {n} (allowed {allowed.get(rule, 0)})" for rule, n in sorted(found.items())
             if allowed is not None and n > allowed.get(rule, 0)]
    if worse:
        print("\n".join(worse))
        print("Status: fail: new lint problems")
        return 1
    if args.update or allowed is None:
        BASELINE.parent.mkdir(exist_ok=True)
        BASELINE.write_text(json.dumps(dict(sorted(found.items())), indent=2) + "\n", encoding="utf-8")
    print(f"Status: pass: {sum(found.values())} known problems left ({', '.join(ran)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
