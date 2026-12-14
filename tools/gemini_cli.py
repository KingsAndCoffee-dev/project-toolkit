#!/usr/bin/env python3
"""GEMINI CLI: cross-platform Gemini helper with OS secret storage, privacy guard and image confirmation.

    python3 path/to/gemini_cli.py setup                     # store GEMINI_API_KEY safely (never printed)
    python3 path/to/gemini_cli.py ask "question"            # quick text answer (or pipe stdin)
    python3 path/to/gemini_cli.py research "question"       # web-grounded answer with source links
    python3 path/to/gemini_cli.py image "prompt" [--out D]  # interactive typed-yes image generation

Secret lookup order: GEMINI_API_KEY env var -> macOS Keychain / Linux secret-tool / Windows DPAPI / 0600 file.
Stdlib only; works on Windows, macOS and Linux.
"""

from __future__ import annotations

import argparse
import base64
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

SERVICE = "gemini-api-key"
KEY_FILE = Path.home() / ".config" / "project-toolkit" / "gemini.key"
WIN_KEY_FILE = Path.home() / ".config" / "project-toolkit" / "gemini.dpapi"
PRIVATE_RE = re.compile(
    r"(ssn|social security|medicare|ssdi|bank|routing|card number|password|invoice|"
    r"customer list|@gmail\.com|@outlook\.com)",
    re.I,
)


def load_key() -> str:
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key
    user = getpass.getuser()
    if sys.platform == "darwin" and shutil.which("security"):
        for svc in (SERVICE, "GEMINI_API_KEY"):
            r = subprocess.run(
                ["security", "find-generic-password", "-s", svc, "-a", user, "-w"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip()
            r = subprocess.run(
                ["security", "find-generic-password", "-s", svc, "-w"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip()
    elif sys.platform.startswith("linux") and shutil.which("secret-tool"):
        r = subprocess.run(
            ["secret-tool", "lookup", "service", SERVICE, "user", user],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    elif sys.platform == "win32" and WIN_KEY_FILE.is_file():
        ps = shutil.which("powershell") or shutil.which("pwsh")
        if ps:
            script = (
                f"$s = Get-Content -Raw '{WIN_KEY_FILE}' | ConvertTo-SecureString; "
                "[Runtime.InteropServices.Marshal]::PtrToStringAuto("
                "[Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))"
            )
            r = subprocess.run([ps, "-NoProfile", "-Command", script], capture_output=True, text=True)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip()
    if KEY_FILE.is_file():
        return KEY_FILE.read_text(encoding="utf-8").strip()
    return ""


def save_key(key: str) -> str:
    user = getpass.getuser()
    if sys.platform == "darwin" and shutil.which("security"):
        subprocess.run(["security", "add-generic-password", "-s", SERVICE, "-a", user, "-w", key, "-U"], check=True)
        return "macOS Keychain"
    if sys.platform.startswith("linux") and shutil.which("secret-tool"):
        subprocess.run(
            ["secret-tool", "store", "--label=Gemini API key", "service", SERVICE, "user", user],
            input=key, text=True, check=True,
        )
        return "Linux Secret Service (secret-tool)"
    if sys.platform == "win32":
        ps = shutil.which("powershell") or shutil.which("pwsh")
        if ps:
            WIN_KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
            script = (
                "$k = [Console]::In.ReadToEnd().Trim(); "
                f"$k | ConvertTo-SecureString -AsPlainText -Force | ConvertFrom-SecureString | Set-Content '{WIN_KEY_FILE}'"
            )
            subprocess.run([ps, "-NoProfile", "-Command", script], input=key, text=True, check=True)
            return f"Windows DPAPI ({WIN_KEY_FILE})"
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    KEY_FILE.write_text(key + "\n", encoding="utf-8")
    if os.name != "nt":
        os.chmod(KEY_FILE, 0o600)
    return f"private file ({KEY_FILE})"


def call_gemini(model: str, payload: dict, key: str) -> dict:
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        json.dumps(payload).encode("utf-8"),
        {"Content-Type": "application/json", "x-goog-api-key": key},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:300]
        raise SystemExit(f"Gemini error {exc.code}: {body}") from exc


def cmd_setup() -> int:
    if not sys.stdin.isatty():
        print("Status: fail: run setup in an interactive terminal.", file=sys.stderr)
        return 1
    if load_key():
        ans = input("A Gemini API key is already stored. Replace it? Type yes: ").strip()
        if ans != "yes":
            print("Skipped.")
            return 0
    print("Create a key at https://aistudio.google.com/apikey")
    key = getpass.getpass("Paste Gemini API key (hidden): ").strip()
    if not key:
        print("No key entered. Skipped.")
        return 0
    where = save_key(key)
    print(f"Saved to {where}.")
    return 0


def cmd_ask(question: str, model: str) -> int:
    q = question.strip() or (sys.stdin.read().strip() if not sys.stdin.isatty() else "")
    if not q:
        print('Usage: gemini_cli.py ask "question"', file=sys.stderr)
        return 2
    if PRIVATE_RE.search(q):
        print("Blocked: looks like private money, mail, customer or benefits data.", file=sys.stderr)
        return 3
    key = load_key()
    if not key:
        print("No Gemini API key found. Run: python3 tools/gemini_cli.py setup (or set GEMINI_API_KEY).", file=sys.stderr)
        return 5
    data = call_gemini(model, {"contents": [{"parts": [{"text": q}]}]}, key)
    parts = data["candidates"][0]["content"]["parts"]
    print("".join(p.get("text", "") for p in parts).strip())
    return 0


def cmd_research(question: str, model: str) -> int:
    q = question.strip()
    if not q:
        print('Usage: gemini_cli.py research "question"', file=sys.stderr)
        return 2
    if PRIVATE_RE.search(q):
        print("Blocked: looks like private money, mail, customer or benefits data.", file=sys.stderr)
        return 3
    key = load_key()
    if not key:
        print("No Gemini API key found. Run: python3 tools/gemini_cli.py setup (or set GEMINI_API_KEY).", file=sys.stderr)
        return 5
    payload = {
        "contents": [{"parts": [{"text": "Research this with web search. Short plain answer first, then details. "
                                         "Use at most 15 sources.\n\nQuestion: " + q}]}],
        "tools": [{"google_search": {}}],
    }
    data = call_gemini(model, payload, key)
    cand = (data.get("candidates") or [{}])[0]
    print("".join(p.get("text", "") for p in cand.get("content", {}).get("parts", [])).strip())
    seen: list[tuple[str, str]] = []
    for ch in cand.get("groundingMetadata", {}).get("groundingChunks", []):
        w = ch.get("web", {})
        if w.get("uri") and w["uri"] not in [u for _, u in seen]:
            seen.append((w.get("title", ""), w["uri"]))
    if seen:
        print("\nSources:")
        for i, (title, uri) in enumerate(seen[:15], 1):
            print(f"{i}. {title}  {uri}")
    return 0


def cmd_image(prompt: str, out_dir: Path, model: str) -> int:
    if not prompt.strip():
        print('Usage: gemini_cli.py image "prompt" [--out DIR]', file=sys.stderr)
        return 2
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("Refused: image generation must be started interactively at a terminal.", file=sys.stderr)
        return 4
    key = load_key()
    if not key:
        print("No Gemini API key found. Run: python3 tools/gemini_cli.py setup (or set GEMINI_API_KEY).", file=sys.stderr)
        return 5
    print(f"Model:  {model}\nSaves:  {out_dir}\nPrompt: {prompt}")
    if input("Generate this image? Type yes to go: ").strip() != "yes":
        print("Cancelled.")
        return 0
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
    }
    data = call_gemini(model, payload, key)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    saved = 0
    for cand in data.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            if "inlineData" in part:
                ext = part["inlineData"].get("mimeType", "image/png").split("/")[-1]
                saved += 1
                path = out_dir / f"gemini-{stamp}-{saved}.{ext}"
                path.write_bytes(base64.b64decode(part["inlineData"]["data"]))
                print("Saved:", path)
            elif part.get("text"):
                print("Note:", part["text"].strip())
    if saved == 0:
        print("No image came back (blocked or text-only answer).")
        return 7
    return 0


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Cross-platform Gemini API helper (ask, research, image, setup).")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup", help="Store GEMINI_API_KEY in your OS secret store")
    p_ask = sub.add_parser("ask", help="Ask Gemini a text question")
    p_ask.add_argument("question", nargs="*")
    p_ask.add_argument("--model", default=os.environ.get("GEMINI_ASK_MODEL", "gemini-2.5-flash"))
    p_res = sub.add_parser("research", help="Web-grounded research with source links")
    p_res.add_argument("question", nargs="*")
    p_res.add_argument("--model", default=os.environ.get("GEMINI_RESEARCH_MODEL", "gemini-2.5-flash"))
    p_img = sub.add_parser("image", help="Generate an image (interactive typed-yes required)")
    p_img.add_argument("prompt", nargs="+")
    p_img.add_argument("--out", type=Path, default=Path.home() / "Pictures" / "gemini")
    p_img.add_argument("--model", default=os.environ.get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image"))
    args = parser.parse_args(argv)

    if args.cmd == "setup":
        return cmd_setup()
    if args.cmd == "ask":
        return cmd_ask(" ".join(args.question), args.model)
    if args.cmd == "research":
        return cmd_research(" ".join(args.question), args.model)
    if args.cmd == "image":
        return cmd_image(" ".join(args.prompt), args.out, args.model)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
