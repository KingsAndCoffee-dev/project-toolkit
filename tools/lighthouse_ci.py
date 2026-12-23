#!/usr/bin/env python3
"""LIGHTHOUSE CI: lab scores for performance, accessibility, best practices, and SEO.

CONTACTS: loads only the page URL you name, in a local browser, through Lighthouse CI.

    python3 tools/lighthouse_ci.py URL [--out DIR]

Needs Node and `@lhci/cli` (`lhci`). Does not install it. Lab numbers only; field Core Web Vitals need real-user data.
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
    ap.add_argument("--out", type=Path, default=Path(".toolkit/lighthouse-ci"), help="report folder")
    args = ap.parse_args(argv)
    cli = find_bin(["lhci"])
    if not cli:
        return missing("lighthouse-ci", "Install @lhci/cli so `lhci` is on PATH.")
    args.out.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    chrome = which_chrome()
    if chrome:
        env.setdefault("CHROME_PATH", chrome)
    cmd = [
        str(cli),
        "collect",
        f"--url={args.url}",
        "--numberOfRuns=1",
        f"--settings.chromeFlags=--headless --no-sandbox",
    ]
    print(" ".join(cmd))
    code = subprocess.run(cmd, cwd=args.out, env=env).returncode
    return code


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        raise SystemExit(0)
    raise SystemExit(main())
