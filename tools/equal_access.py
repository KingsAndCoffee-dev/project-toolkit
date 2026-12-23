#!/usr/bin/env python3
"""EQUAL ACCESS: run the IBM accessibility checker on a page URL.

CONTACTS: loads only the page URL you name, in a local browser, through the installed checker.

    python3 tools/equal_access.py URL [--policy WCAG_2_2] [--out DIR]

Needs Node and the accessibility-checker CLI (`achecker`). Does not install it.
Default policy is WCAG_2_2. Put the URL after the flags.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _design_cli import find_bin, missing, which_chrome  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("url", help="http(s) URL of the page to scan")
    ap.add_argument("--policy", default="WCAG_2_2", help="policy id, default WCAG_2_2")
    ap.add_argument("--out", type=Path, default=Path(".toolkit/equal-access"), help="report folder")
    args = ap.parse_args(argv)
    cli = find_bin(["achecker", "accessibility-checker"])
    if not cli:
        return missing("equal-access", "Install accessibility-checker so `achecker` is on PATH.")
    args.out.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    chrome = which_chrome()
    if chrome:
        env.setdefault("CHROME_PATH", chrome)
    cmd = [str(cli), "--policies", args.policy, "--outputFolder", str(args.out), args.url]
    print(" ".join(cmd))
    return subprocess.run(cmd, env=env).returncode


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        raise SystemExit(0)
    raise SystemExit(main())
