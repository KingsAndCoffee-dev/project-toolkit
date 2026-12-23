#!/usr/bin/env python3
"""OPENSEO: local SEO report for title, canonical, social tags, and structured data.

CONTACTS: requests the page URL you name. The PageSpeed tab is not used; it needs a Google API key.

    python3 tools/openseo_check.py URL

Needs the OpenSEO CLI on PATH, or OPENSEO_BIN pointing at the binary. Does not install it.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _design_cli import find_bin, missing  # noqa: E402


def find_openseo() -> Path | None:
    env = os.environ.get("OPENSEO_BIN")
    if env and Path(env).exists():
        return Path(env)
    return find_bin(["openseo"])


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("url", help="http(s) URL of the page to scan")
    args = ap.parse_args(argv)
    cli = find_openseo()
    if not cli:
        return missing("OpenSEO", "Put the OpenSEO CLI on PATH, or set OPENSEO_BIN to the binary.")
    cmd = [str(cli), "report", args.url]
    print(" ".join(cmd))
    return subprocess.run(cmd).returncode


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        raise SystemExit(0)
    raise SystemExit(main())
