#!/usr/bin/env python3
"""BACKSTOPJS: compare page screenshots against a saved reference.

CONTACTS: loads only the pages named in the BackstopJS config, in a local browser.

    python3 tools/backstop_check.py [test|reference|approve] [--config backstop.json]

Needs Node and the BackstopJS CLI (`backstop`). Does not install it.
Run `reference` once, then `test`. Freeze motion before treating a small pixel mismatch as a fail.
This wrapper does not run `init`, which overwrites config files.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _design_cli import find_bin, missing, which_chrome  # noqa: E402

COMMANDS = ("test", "reference", "approve")


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", nargs="?", default="test", choices=COMMANDS, help="BackstopJS command, default test")
    ap.add_argument("--config", type=Path, default=Path("backstop.json"), help="BackstopJS config file")
    args = ap.parse_args(argv)
    cli = find_bin(["backstop"])
    if not cli:
        return missing("BackstopJS", "Install backstopjs so `backstop` is on PATH.")
    if not args.config.is_file():
        print(f"Status: fail: config not found: {args.config}")
        print("Pass --config PATH to a BackstopJS config. This wrapper does not write one.")
        return 1
    env = os.environ.copy()
    chrome = which_chrome()
    if chrome:
        env.setdefault("CHROME_PATH", chrome)
    cmd = [str(cli), args.command, "--config", str(args.config)]
    print(" ".join(cmd))
    return subprocess.run(cmd, env=env).returncode


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        raise SystemExit(0)
    raise SystemExit(main())
