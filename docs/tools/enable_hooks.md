# T27 — Enable Hooks (`enable_hooks.py`)

> **Agents & rules** · Install AI tool hooks · Risk: `confirm` · Cartridge: `tk_enable_hooks`

ENABLE HOOKS: turns the toolkit on for Claude Code, once, so every new prompt starts with it already working.

**CLI examples:**
```bash
python3 toolkit/tools/enable_hooks.py              show what would change (changes nothing)
python3 toolkit/tools/enable_hooks.py --write      add the hooks to <project>/.claude/settings.json
python3 toolkit/tools/enable_hooks.py --agent codex|gemini|all   do the same for Codex or Gemini CLI (prompt hook)
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T27 enable_hooks Install AI tool hooks"`
- **Run once:** `icm-actuator run "run T27 enable hooks"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T27 enable hooks"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T27 enable hooks", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/enable_hooks.py
```
