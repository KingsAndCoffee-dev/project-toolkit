# T47 — UI Render (`ui_render.cjs`)

> **Web & design** · Inspect rendered pages · Risk: `safe` · Cartridge: `tk_ui_render`

ROAST RENDER: checks the page a browser really draws, which regex cannot see.

**CLI examples:**
```bash
Usage: node path/to/ui_render.cjs <url-or-html-file> [--shots DIR] [--json]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T47 ui_render Inspect rendered pages"`
- **Run once:** `icm-actuator run "run T47 ui render"`
- **Batch:** `icm-actuator batch "run T47 ui render"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T47 ui render", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
node tools/ui_render.cjs
```
