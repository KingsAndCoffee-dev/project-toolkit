#!/usr/bin/env python3
"""PA11Y: scan a page URL with the htmlcs runner.

CONTACTS: loads only the page URL you name, in a local browser, through the installed checker.

    python3 tools/pa11y_check.py URL [--out DIR] [--standard WCAG2AA]

Needs Node and the pa11y CLI. Does not install it.
Uses the htmlcs runner. The axe runner is not used; it counts incomplete contrast checks as errors.
"""

from __future__ import annotations

import argparse
import json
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
    ap.add_argument("--standard", default="WCAG2AA", help="htmlcs standard, default WCAG2AA")
    ap.add_argument("--out", type=Path, default=Path(".toolkit/pa11y"), help="working folder for the config")
    args = ap.parse_args(argv)
    cli = find_bin(["pa11y"])
    if not cli:
        return missing("Pa11y", "Install pa11y so `pa11y` is on PATH.")
    args.out.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    chrome = which_chrome()
    if chrome:
        env.setdefault("CHROME_PATH", chrome)
    config = {
        "chromeLaunchConfig": {
            "args": ["--no-sandbox", "--disable-gpu"],
        },
        "timeout": 30000,
    }
    if chrome:
        config["chromeLaunchConfig"]["executablePath"] = chrome
    config_path = args.out / "pa11y.json"
    config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    cmd = [
        str(cli),
        "--runner",
        "htmlcs",
        "--standard",
        args.standard,
        "--config",
        str(config_path),
        args.url,
    ]
    print(" ".join(cmd))
    return subprocess.run(cmd, env=env).returncode


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        raise SystemExit(0)
    raise SystemExit(main())
