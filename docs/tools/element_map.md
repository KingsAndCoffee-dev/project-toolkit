# T26 — Element Map (`element_map.cjs`)

> **Web & design** · Record page elements · Risk: `safe` · Cartridge: `tk_element_map`

ELEMENT MAP: records what a page really is, element by element: where each piece sits, how big it is, and its key styles.

**CLI examples:**
```bash
Usage: node path/to/element_map.cjs <html-file-or-url> [--width 1440] [--height 900] [--out spec.json]
Needs Playwright (same as ui_render.cjs). Output feeds: python3 tools/design_spec.py summary|compare
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T26 element_map Record page elements"`
- **Run once:** `icm-actuator run "run T26 element map"`
- **Batch:** `icm-actuator batch "run T26 element map"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T26 element map", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
node tools/element_map.cjs
```
