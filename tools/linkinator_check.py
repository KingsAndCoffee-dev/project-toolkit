#!/usr/bin/env python3
"""LINKINATOR: crawl a page and check live links, including http(s).

CONTACTS: requests the page URL you name and the links that page points to.

    python3 tools/linkinator_check.py URL

Needs Node and the linkinator CLI. Does not install it. Markdown-only checks stay in link_check.py.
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
    ap.add_argument("url", help="http(s) URL or local HTML file to crawl")
    args = ap.parse_args(argv)
    cli = find_bin(["linkinator"])
    if not cli:
        return missing("linkinator", "Install linkinator so `linkinator` is on PATH.")
    cmd = [str(cli), args.url]
    print(" ".join(cmd))
    return subprocess.run(cmd).returncode


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        raise SystemExit(0)
    raise SystemExit(main())
