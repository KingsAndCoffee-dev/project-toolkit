#!/usr/bin/env python3
"""FIRST POUR: run once after copying the toolkit, to confirm it works on this computer.

    python3 path/to/tools/first_pour.py     (on Windows: py path\\to\\tools\\first_pour.py)

Checks Python, git and Node, then runs the virtual test in temporary folders. Installs and changes nothing.
"""
import shutil
import subprocess
import sys
from pathlib import Path

missing = [] if sys.version_info >= (3, 9) else ["Python 3.9 or newer"]
missing += [name for name in ("git", "node") if not shutil.which(name)]
if missing:
    print(f"Status: fail: install {', '.join(missing)}, then run this again")
    raise SystemExit(1)
test = Path(__file__).resolve().parent.parent / "tests" / "virtual_test.py"
if not test.is_file():
    print("Status: fail: tests/virtual_test.py is missing; copy the whole toolkit folder")
    raise SystemExit(1)
code = subprocess.run([sys.executable, str(test)]).returncode
if code == 0:
    tests_dir = test.parent
    for unit in sorted(tests_dir.glob("*_test.py")):
        if unit.name == "virtual_test.py":
            continue
        code = subprocess.run([sys.executable, "-m", "unittest", str(unit)]).returncode
        if code != 0:
            break
if code == 0:
    print(f"Next: open {test.parent.parent / 'START-HERE.md'}")
raise SystemExit(code)
