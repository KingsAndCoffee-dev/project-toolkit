"""Connect this computer's apps to the actuator, toolkit and local model. Safe to run again.

Expects icm-actuator/, project-toolkit/, local-ai/ and .claude/hooks/icm_route.py in the parent folder.
Each settings file is copied to <name>.bak-setup before its first change.
"""
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import sysconfig
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOME = pathlib.Path.home()
PY = pathlib.Path(sys.executable).as_posix()
ROUTER = f'"{PY}" "{(ROOT / ".claude/hooks/icm_route.py").as_posix()}"'
MCP_NAME = "royal-roast-toolkit"
MCP = {"command": PY, "args": [(ROOT / "project-toolkit/tools/mcp_server.py").as_posix()],
       "env": {"TOOLKIT_ROOT": ROOT.as_posix()}}


def backup(path: pathlib.Path) -> None:
    copy = path.with_name(path.name + ".bak-setup")
    if path.exists() and not copy.exists():
        shutil.copy2(path, copy)


def load(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def save(path: pathlib.Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def add_router(path: pathlib.Path, agent: str) -> None:
    data = load(path)
    blocks = data.setdefault("hooks", {}).setdefault("UserPromptSubmit", [])
    if any("icm_route.py" in h.get("command", "") for b in blocks for h in b.get("hooks", [])):
        return
    # Codex on Windows runs the line through cmd.exe, which mangles a line that starts and ends with a quote.
    command = ROUTER.replace(f'"{PY}"', PY) if agent == "codex" and " " not in PY else ROUTER
    blocks.append({"hooks": [{"type": "command", "command": command, "timeout": 15}]})
    save(path, data)


def main() -> None:
    claude = HOME / ".claude" / "settings.json"
    codex_hooks = HOME / ".codex" / "hooks.json"
    claude_json = HOME / ".claude.json"
    desktop = pathlib.Path(os.environ["APPDATA"]) / "Claude" / "claude_desktop_config.json"
    codex_toml = HOME / ".codex" / "config.toml"
    for path in (claude, codex_hooks, claude_json, desktop, codex_toml):
        backup(path)

    add_router(claude, "claude")
    add_router(codex_hooks, "codex")
    for agent in ("claude", "codex"):
        done = subprocess.run([sys.executable, str(ROOT / "project-toolkit/tools/enable_hooks.py"), "--agent", agent,
                               "--user", "--write"], capture_output=True, text=True, check=False)
        print(f"toolkit hooks ({agent}): rc={done.returncode}")

    for path, entry in ((claude_json, {"type": "stdio", **MCP}), (desktop, MCP)):
        data = load(path)
        data.setdefault("mcpServers", {})[MCP_NAME] = entry
        save(path, data)
        print(f"toolkit connector: {path}")

    text = codex_toml.read_text(encoding="utf-8-sig") if codex_toml.exists() else ""
    if MCP_NAME not in text:
        text += (f"\n[mcp_servers.{MCP_NAME}]\ncommand = '{PY}'\nargs = ['{MCP['args'][0]}']\n"
                 f"\n[mcp_servers.{MCP_NAME}.env]\nTOOLKIT_ROOT = '{ROOT.as_posix()}'\n")
        tomllib.loads(text)
        codex_toml.parent.mkdir(parents=True, exist_ok=True)
        codex_toml.write_text(text, encoding="utf-8")
    print(f"toolkit connector: {codex_toml}")

    shim = pathlib.Path(sysconfig.get_path("scripts")) / "icm-actuator.cmd"
    shim.parent.mkdir(parents=True, exist_ok=True)
    shim.write_text(f'@echo off\nset PYTHONIOENCODING=utf-8\n"{sys.executable}" "{ROOT / "icm-actuator/bin/icm-actuator"}" %*\n')
    print(f"command: {shim}")

    startup = pathlib.Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup"
    link = startup / "Local AI bridge.lnk"
    pythonw = pathlib.Path(sys.executable).with_name("pythonw.exe")
    script = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{link}');"
              f"$s.TargetPath='{pythonw}';$s.Arguments='\"{ROOT / 'local-ai/bridge.py'}\"';"
              f"$s.WorkingDirectory='{ROOT / 'local-ai'}';$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True)
    print(f"sign-in shortcut: {link}")

    manifest = HOME / ".ollama/models/manifests/registry.ollama.ai/library/qwen3.5/4b"
    for layer in load(manifest)["layers"]:
        digest = hashlib.sha256()
        with open(HOME / ".ollama/models/blobs" / layer["digest"].replace(":", "-"), "rb") as blob:
            for chunk in iter(lambda: blob.read(1 << 22), b""):
                digest.update(chunk)
        assert "sha256:" + digest.hexdigest() == layer["digest"], "model file is corrupt"
    print("model files: checksums OK")


if __name__ == "__main__":
    main()
