# T97 — Tool First (`tool_first.py`)

> **Agents & rules** · Match tools per ask · Risk: `safe` · Cartridge: `tk_tool_first`

TOOL FIRST: split a prompt into its separate asks, find what we already have for each one, and name who does each.

**CLI examples:**
```bash
python3 tool_first.py "take screenshots of the menus, then compare them"     show the asks, tools and handlers
python3 tool_first.py --root DIR tools "screenshot"                          search tools, actions, shelf, answers and finds
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T97 tool_first Match tools per ask"`
- **Run once:** `icm-actuator run "run T97 tool first"`
- **Batch:** `icm-actuator batch "run T97 tool first"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T97 tool first", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/tool_first.py
```
