# T78 — Tool Guides (`tool_guides.py`)

> **Agents & rules** · ICM actuator tool guides · Risk: `safe` · Cartridge: `tk_tool_guides`

TOOL GUIDES: generate, view, and verify Markdown ICM-actuator guides for all toolkit tools.

**CLI examples:**
```bash
python3 tools/tool_guides.py generate
python3 tools/tool_guides.py show T01
python3 tools/tool_guides.py check
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T78 tool_guides ICM actuator tool guides"`
- **Run once:** `icm-actuator run "run T78 tool guides"`
- **Batch:** `icm-actuator batch "run T78 tool guides"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T78 tool guides", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/tool_guides.py check
```
