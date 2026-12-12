#!/usr/bin/env python3
"""Run every check listed in gate.json, one line each. Full logs go to .toolkit/logs/.

    python3 path/to/gate.py [gate.json]     (run from your project root)

Each step is {"name": "...", "run": ["cmd", "arg"], "cwd": "optional", "env": {optional}}. Stdlib only.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def main() -> int:
    config = Path(sys.argv[1] if len(sys.argv) > 1 else "gate.json")
    steps = json.loads(config.read_text(encoding="utf-8"))["steps"]
    logs = Path(".toolkit/logs")
    logs.mkdir(parents=True, exist_ok=True)
    failed = 0
    for step in steps:
        started = time.monotonic()
        name, *rest = step["run"]
        cwd = Path(step.get("cwd", "."))
        local = cwd / name
        program = sys.executable if name in ("python", "python3") else (
            str(local.absolute()) if ("/" in name or os.sep in name) and local.is_file() else shutil.which(name) or name)
        try:
            done = subprocess.run([program, *rest], cwd=step.get("cwd", "."), env={**os.environ, **step.get("env", {})},
                                  capture_output=True, text=True, encoding="utf-8", errors="replace")
            code, text = done.returncode, done.stdout + done.stderr
        except OSError as exc:
            code, text = 1, str(exc)
        (logs / f"{step['name']}.log").write_text(text, encoding="utf-8")
        failed += code != 0
        print(f"- {'pass' if code == 0 else 'FAIL'} {step['name']} ({time.monotonic() - started:.0f}s)", flush=True)
    print(f"Status: {'pass' if not failed else f'fail: {failed} step(s)'}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
