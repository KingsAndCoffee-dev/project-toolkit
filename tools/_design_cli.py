"""Find optional design CLIs already installed on this computer. Does not install anything."""

from __future__ import annotations

import os
import shutil
from pathlib import Path


def which_chrome() -> str | None:
    env = os.environ.get("CHROME_PATH") or os.environ.get("GOOGLE_CHROME_BIN")
    if env and Path(env).exists():
        return env
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"):
        found = shutil.which(name)
        if found:
            return found
    mac = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    return str(mac) if mac.exists() else None


# One stray quote in the Windows PATH hides node from every .cmd launcher.
os.environ["PATH"] = os.environ.get("PATH", "").replace('"', "")


for _root in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
    _chrome = Path(os.environ.get(_root, "")) / "Google/Chrome/Application/chrome.exe"
    if os.environ.get(_root) and _chrome.is_file():
        os.environ.setdefault("PUPPETEER_EXECUTABLE_PATH", str(_chrome))  # the accessibility checker's browser
        break


def find_bin(names: list[str], extra: list[Path] | None = None) -> Path | None:
    for name in names:
        found = shutil.which(name)
        if found:
            return Path(found)
    roots = [Path.cwd(), Path(__file__).resolve().parent.parent]
    if extra:
        roots.extend(extra)
    seen: set[Path] = set()
    for root in roots:
        for folder in [root, *root.parents]:
            if folder in seen:
                continue
            seen.add(folder)
            bindir = folder / "node_modules" / ".bin"
            for name in names:
                candidate = bindir / name
                if candidate.exists():
                    return candidate
                win = bindir / f"{name}.cmd"
                if win.exists():
                    return win
    return None


def missing(tool: str, install: str) -> int:
    print(f"Status: fail: {tool} is not installed. {install}")
    print("This wrapper does not install packages. Ask before adding a dependency.")
    return 2
