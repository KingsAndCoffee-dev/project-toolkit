from __future__ import annotations

import json
import os
import plistlib
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from .engine import is_llama_server_alive
from .platform_util import find_llama_binary

PLIST_LABEL = "com.icm-actuator"
DEFAULT_PORT = 9931


def plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{PLIST_LABEL}.plist"


def log_path() -> Path:
    return Path.home() / "Library" / "Logs" / "icm-actuator-server.log"


def build_launch_agent_dict(
    llama_server_bin: str,
    model_path: Path,
    port: int = DEFAULT_PORT,
    ctx_total: int = 2048,
    parallel: int = 4,
    cache_reuse: int = 256,
) -> Dict[str, Any]:
    """Build macOS LaunchAgent plist dictionary for always-on warm llama-server."""
    log_file = str(log_path())
    return {
        "Label": PLIST_LABEL,
        "ProgramArguments": [
            llama_server_bin,
            "-m",
            str(model_path),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "-c",
            str(ctx_total),
            "--parallel",
            str(parallel),
            "-ngl",
            "99",
            "--no-webui",
            "--cache-prompt",
            "--cache-reuse",
            str(cache_reuse),
        ],
        "RunAtLoad": True,
        "KeepAlive": True,
        "ProcessType": "Background",
        "StandardOutPath": log_file,
        "StandardErrorPath": log_file,
    }


def daemon_status(server_url: str = f"http://127.0.0.1:{DEFAULT_PORT}") -> Dict[str, Any]:
    p = plist_path()
    return {
        "label": PLIST_LABEL,
        "plist_exists": p.exists(),
        "plist_path": str(p),
        "server_url": server_url,
        "server_alive": is_llama_server_alive(server_url, timeout=0.3),
        "log_path": str(log_path()),
    }


def install_launch_agent(model_path: Path, port: int = DEFAULT_PORT) -> Dict[str, Any]:
    if sys.platform != "darwin":
        raise RuntimeError("LaunchAgent daemon install is only supported on macOS.")
    if not model_path.exists():
        raise FileNotFoundError(f"Missing GGUF model: {model_path}")
    srv_bin = find_llama_binary("llama-server")
    if not shutil.which(srv_bin) and not Path(srv_bin).exists():
        raise FileNotFoundError("llama-server binary not found on PATH.")

    p = plist_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    log_path().parent.mkdir(parents=True, exist_ok=True)

    plist_data = build_launch_agent_dict(srv_bin, model_path.resolve(), port=port)
    with p.open("wb") as fh:
        plistlib.dump(plist_data, fh)

    uid = str(os.getuid())
    target = f"gui/{uid}/{PLIST_LABEL}"
    subprocess.run(["launchctl", "bootout", target], capture_output=True, text=True, check=False)
    boot = subprocess.run(["launchctl", "bootstrap", f"gui/{uid}", str(p)], capture_output=True, text=True, check=False)
    if boot.returncode != 0:
        # Fallback for older macOS launchctl contexts
        subprocess.run(["launchctl", "unload", str(p)], capture_output=True, text=True, check=False)
        load = subprocess.run(["launchctl", "load", "-w", str(p)], capture_output=True, text=True, check=False)
        if load.returncode != 0:
            raise RuntimeError(f"launchctl load failed: {boot.stderr.strip()} | {load.stderr.strip()}")

    url = f"http://127.0.0.1:{port}"
    alive = False
    for _ in range(80):
        if is_llama_server_alive(url, timeout=0.25):
            alive = True
            break
        time.sleep(0.1)

    return {"installed": True, "plist": str(p), "server_url": url, "server_alive": alive, "model": str(model_path)}


def uninstall_launch_agent() -> Dict[str, Any]:
    p = plist_path()
    if sys.platform == "darwin" and p.exists():
        uid = str(os.getuid())
        subprocess.run(["launchctl", "bootout", f"gui/{uid}/{PLIST_LABEL}"], capture_output=True, text=True, check=False)
        p.unlink(missing_ok=True)
        return {"uninstalled": True, "plist_removed": True}
    return {"uninstalled": True, "plist_removed": False}


def run_startup_preflight(
    project_root: Path,
    cartridges_dir: Path,
    model_path: Optional[Path],
    server_url: str = f"http://127.0.0.1:{DEFAULT_PORT}",
    trigger_os_prompts: bool = True,
) -> Dict[str, Any]:
    """One-time startup check: verifies folder access, triggers macOS Automation check, and tests warm server."""
    checks: List[Dict[str, Any]] = []

    # 1. Folder readability checks (cartridges & project root)
    carts_ok = cartridges_dir.exists() and any(cartridges_dir.rglob("*.json"))
    checks.append({"name": "cartridges_read", "ok": carts_ok, "detail": str(cartridges_dir)})

    # 2. Local model presence
    model_ok = bool(model_path and model_path.exists())
    checks.append({"name": "nano_model", "ok": model_ok, "detail": str(model_path) if model_path else "missing"})

    # 3. Warm llama-server health
    srv_ok = is_llama_server_alive(server_url, timeout=0.4)
    checks.append({"name": "warm_server", "ok": srv_ok, "detail": server_url})

    # 4. Trigger non-destructive macOS Shortcuts/Automation prompt once up front
    if trigger_os_prompts and sys.platform == "darwin" and shutil.which("shortcuts"):
        proc = subprocess.run(["shortcuts", "list"], capture_output=True, text=True, timeout=10, check=False)
        checks.append({
            "name": "macos_shortcuts_tcc",
            "ok": proc.returncode == 0,
            "detail": f"{len(proc.stdout.splitlines())} shortcuts visible" if proc.returncode == 0 else proc.stderr.strip()[:120],
        })

    # 5. Live warm inference smoke check (zero side effects)
    if srv_ok:
        try:
            payload = json.dumps({
                "model": "icm-nano", "temperature": 0.0, "max_tokens": 24,
                "messages": [{"role": "user", "content": "Reply with OK"}],
            }).encode("utf-8")
            req = urllib.request.Request(server_url.rstrip("/") + "/v1/chat/completions", data=payload, headers={"Content-Type": "application/json"}, method="POST")
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            t0 = time.monotonic()
            with opener.open(req, timeout=10) as resp:
                ok_infer = resp.status == 200
            ms = int((time.monotonic() - t0) * 1000)
            checks.append({"name": "warm_inference", "ok": ok_infer, "detail": f"{ms}ms"})
        except Exception as exc:
            checks.append({"name": "warm_inference", "ok": False, "detail": str(exc)})

    all_ok = all(c["ok"] for c in checks)
    return {"status": "pass" if all_ok else "warn", "checks": checks}
