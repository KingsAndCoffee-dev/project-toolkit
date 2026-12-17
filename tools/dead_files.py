#!/usr/bin/env python3
"""DEAD FILES: find empty directories and zero-byte files in a project (read-only).

    python3 tools/dead_files.py [--root .]

Skips build, cache, OS metadata, and active-process lock/marker files. Never delete
files or folders without verifying no OS, build tool, or running process relies on them.
Stdlib only.
"""
from __future__ import annotations
import argparse, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from init import unsafe_root_reason  # noqa: E402

SKIP = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "env", ".toolkit",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".nox", ".next",
    ".nuxt", ".svelte-kit", ".output", ".cache", "dist", "build", "out",
    "target", "coverage", ".gradle", ".idea", ".vs", "logs", "tmp",
}
SKIP_FILES = {
    "__init__.py", ".gitkeep", ".keep", ".nojekyll", "py.typed",
    ".localized", "Icon\r", ".DS_Store", "desktop.ini", "Thumbs.db",
}
SKIP_SUFFIXES = {".lock", ".pid", ".sock", ".lck"}


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    args = ap.parse_args(argv)
    if reason := unsafe_root_reason(args.root):
        print(f"Status: fail: refusing to scan {reason}; pass a project folder.")
        return 1
    found = []
    for dp, dn, fn in os.walk(args.root):
        dn[:] = [d for d in dn if d not in SKIP]
        if not dn and not fn and Path(dp) != args.root:
            found.append(f"EMPTY_DIR   {Path(dp).relative_to(args.root)}")
        for f in fn:
            if f in SKIP_FILES or Path(f).suffix.lower() in SKIP_SUFFIXES:
                continue
            p = Path(dp) / f
            try:
                if not p.is_symlink() and p.stat().st_size == 0:
                    found.append(f"EMPTY_FILE  {p.relative_to(args.root)}")
            except OSError:
                continue
    for item in found:
        print(item)
    if found:
        print("Note: read-only check; never delete files or folders used by active or OS processes.")
    print(f"Status: {'fail' if found else 'pass'}: {len(found)} dead item(s)")
    return 1 if found else 0

if __name__ == "__main__":
    raise SystemExit(main())
