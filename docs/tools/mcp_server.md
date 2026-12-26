# T34 — MCP Server (`mcp_server.py`)

> **Agents & rules** · Expose toolkit via MCP · Risk: `confirm` · Cartridge: `tk_mcp_server`

MCP SERVER: lets an AI tool ask the toolkit directly, instead of running shell commands.

**CLI examples:**
```bash
Speaks the Model Context Protocol (JSON lines over stdio), so Claude Code, Codex and Gemini CLI can all use it. See enable_hooks.py --mcp.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T34 mcp_server Expose toolkit via MCP"`
- **Run once:** `icm-actuator run "run T34 mcp server"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T34 mcp server"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T34 mcp server", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/mcp_server.py
```
