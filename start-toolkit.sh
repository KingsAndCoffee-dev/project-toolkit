#!/bin/sh
# Run this file (./start-toolkit.sh) to open the Project Toolkit window. Needs Python 3.
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then
  python3 tools/toolkit_ui.py --folder ..
else
  echo "Python 3 is not installed yet. It is free and needed once."
  echo "Opening the download page; install it, then double-click this file again."
  xdg-open "https://www.python.org/downloads/" 2>/dev/null
fi
