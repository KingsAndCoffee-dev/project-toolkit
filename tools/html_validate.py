#!/usr/bin/env python3
"""HTML VALIDATE: lint HTML files for markup errors.

CONTACTS: reads only the HTML files you name. It does not load a page.

    python3 tools/html_validate.py FILE [FILE ...]

Needs Node and the html-validate CLI. Does not install it.
Pass HTML files, not a live URL. Complements markuplint.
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
    ap.add_argument("paths", nargs="+", help="HTML file or folder to lint")
    args = ap.parse_args(argv)
    cli = find_bin(["html-validate"])
    if not cli:
        return missing("html-validate", "Install html-validate so `html-validate` is on PATH.")
    cmd = [str(cli), *args.paths]
    print(" ".join(cmd))
    return subprocess.run(cmd).returncode


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        raise SystemExit(0)
    raise SystemExit(main())
