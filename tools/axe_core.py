#!/usr/bin/env python3
"""AXE CORE: run the axe-core CLI on a page URL.

CONTACTS: loads only the page URL you name, in a local browser, through the installed checker.

    python3 tools/axe_core.py URL [--out DIR]

Needs Node and `@axe-core/cli` (`axe`). Does not install it.
The official CLI needs a ChromeDriver that matches the installed Chrome.
Incomplete checks, including some contrast hits, stay in the report for a person to read.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _design_cli import find_bin, missing, which_chrome  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("url", help="http(s) URL of the page to scan")
    ap.add_argument("--out", type=Path, default=Path(".toolkit/axe-core"), help="report folder")
    args = ap.parse_args(argv)
    cli = find_bin(["axe"])
    if not cli:
        return missing("axe-core", "Install @axe-core/cli so `axe` is on PATH.")
    args.out.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    chrome = which_chrome()
    if chrome:
        env.setdefault("CHROME_PATH", chrome)
    cmd = [str(cli), args.url, "--exit", "--dir", str(args.out)]
    if chrome:
        cmd.extend(["--chrome-path", chrome])
    driver = shutil.which("chromedriver")
    if driver:
        cmd.extend(["--chromedriver-path", driver])
    print(" ".join(cmd))
    return subprocess.run(cmd, env=env).returncode


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        raise SystemExit(0)
    raise SystemExit(main())
