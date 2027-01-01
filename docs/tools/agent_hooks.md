# T18 — Agent Hooks (`agent_hooks.py`)

> **Agents & rules** · Guard agent actions · Risk: `safe` · Cartridge: `tk_agent_hooks`

AGENT HOOKS: turns the rules in AGENTS.md into enforced guards for Claude Code.

**CLI examples:**
```bash
python3 path/to/agent_hooks.py        (Claude Code runs this as a PreToolUse hook; JSON arrives on stdin)
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T18 agent_hooks Guard agent actions"`
- **Run once:** `icm-actuator run "run T18 agent hooks"`
- **Batch:** `icm-actuator batch "run T18 agent hooks"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T18 agent hooks", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/agent_hooks.py
```
