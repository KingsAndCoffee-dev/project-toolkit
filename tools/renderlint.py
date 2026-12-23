#!/usr/bin/env python3
"""RENDERLINT: check the drawn page for contrast, overflow, overlap, and small text.

CONTACTS: loads only the page URL you name, in a local browser, through the installed checker.

    python3 tools/renderlint.py URL [--out DIR]

Needs Node and the renderlint CLI. Does not install it.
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
    ap.add_argument("--out", type=Path, default=Path(".toolkit/renderlint"), help="working folder for the report")
    args = ap.parse_args(argv)
    cli = find_bin(["renderlint"])
    if not cli:
        return missing("renderlint", "Install @yitec/renderlint so `renderlint` is on PATH.")
    args.out.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    chrome = which_chrome()
    if chrome:
        env.setdefault("CHROME_PATH", chrome)
    cmd = [str(cli), args.url]
    print(" ".join(cmd))
    return subprocess.run(cmd, cwd=args.out, env=env).returncode


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        raise SystemExit(0)
    raise SystemExit(main())
