#!/usr/bin/env python3
"""MARKUPLINT: lint HTML files for names, ARIA, and permitted content.

CONTACTS: reads only the HTML files you name. It does not load a page.

    python3 tools/markuplint_check.py FILE [FILE ...]

Needs Node and the markuplint CLI. Does not install it.
Pass HTML files, not a live URL. Complements html-validate.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _design_cli import find_bin, missing  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="+", help="HTML file or glob to lint")
    args = ap.parse_args(argv)
    cli = find_bin(["markuplint"])
    if not cli:
        return missing("markuplint", "Install markuplint so `markuplint` is on PATH.")
    cmd = [str(cli), *args.paths]
    print(" ".join(cmd))
    return subprocess.run(cmd).returncode


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        raise SystemExit(0)
    raise SystemExit(main())
