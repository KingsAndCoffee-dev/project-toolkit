# T76 — Box Map (`box_map.cjs`)

> **Web & design** · Find nested boxes · Risk: `safe` · Cartridge: `tk_box_map`

Box map for a screen: list every visible rectangle and how deep it sits inside others, and take a picture.

**CLI examples:**
```bash
Usage: node box_map.cjs OUT_DIR URL [URL...] [--keep CSS] [--max-depth N]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T76 box_map Find nested boxes"`
- **Run once:** `icm-actuator run "run T76 box map"`
- **Batch:** `icm-actuator batch "run T76 box map"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T76 box map", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
node tools/box_map.cjs
```
