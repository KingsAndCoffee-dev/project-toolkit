#!/usr/bin/env python3
"""Add a dated line to the top of the Changelog in WORKLOG.md.

    python3 worklog_add.py "what changed" [path/to/WORKLOG.md]
"""
import sys
import time
from pathlib import Path


def add(path: Path, line: str) -> int:
    text = path.read_text(encoding="utf-8")
    head = "## Changelog\n"
    if head not in text:
        text = text.rstrip("\n") + "\n\n" + head
    path.write_text(text.replace(head, f"{head}- {time.strftime('%Y-%m-%d')} {' '.join(line.split())}\n", 1), encoding="utf-8")
    return len(path.read_text(encoding="utf-8").splitlines())


if __name__ == "__main__":
    if len(sys.argv) < 2 or any(a in ("-h", "--help") for a in sys.argv[1:]):
        print(__doc__)
        sys.exit(0 if len(sys.argv) > 1 else 2)
    lines = add(Path(sys.argv[2] if len(sys.argv) > 2 else "WORKLOG.md"), sys.argv[1])
    print(f"Added. {lines} lines" + (" - over 100, move old lines to WORKLOG-archive.md" if lines > 100 else ""))
