# Local AI setup (MAIN-PC), 2026-12-23

## Start the local model
```powershell
python "C:\Users\you\Documents\DSM Agentic Code\local-ai\bridge.py"
```
It starts at sign-in through the "Local AI bridge" shortcut (`shell:startup`; delete it to stop that).
Without it, the actuator falls back to keyword rules.

## What is connected
- Claude Code (`~/.claude/settings.json`): actuator router, toolkit hooks and guard.
- Codex (`~/.codex/hooks.json`, `config.toml`): router, toolkit prompt hook, toolkit MCP server. Trust hooks in Codex.
- Claude app (`claude_desktop_config.json`): toolkit MCP server. Restart the app.
- `~/.claude.json`: toolkit MCP server for Claude Code.
- Command `icm-actuator`: `Python312\Scripts\icm-actuator.cmd`.

## Undo
- Hooks: `python project-toolkit/tools/enable_hooks.py --agent claude --user --remove --write` (and `--agent codex`).
- Router: remove the `icm_route.py` entry from both hook files.
- MCP: remove `royal-roast-toolkit` from the three config files.
- Backups of settings from before: same names ending `.bak-20261223`.

## MSI laptop (set up 2026-12-23)
Same folders under `Documents\DSM Agentic Code`, wired with `python local-ai/setup_machine.py`
(settings backups end `.bak-setup`). No graphics backend override is needed there.
Cold model load measured 55s the first time and 27s the second; the actuator waits 30s.
Syncthing folder `dsm-setup` keeps icm-actuator, project-toolkit, local-ai and .claude/hooks the same on both
computers (deletions sync too). Each computer has its own `.stignore` that limits it to those folders.
App settings files are not synced.

## Known issues
- Ollama 0.40.25's default graphics backend crashes on the RTX 3060 Ti; the bridge uses `cuda_v12`.
  The normal Ollama app is fixed with the user variable `OLLAMA_LLM_LIBRARY=cuda_v12`
  (`fix-ollama-gpu.ps1`, which also shows how to undo it). Remove it once an Ollama update fixes the crash.
- Toolkit self-test: 2 errors on Windows because a git hook calls `python3`.
- Actuator reads "read the README.md file" as a file named `file`.
