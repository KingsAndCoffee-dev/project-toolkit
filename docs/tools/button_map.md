# T20 — Button Map (`button_map.cjs`)

> **Web & design** · Map clickable buttons · Risk: `safe` · Cartridge: `tk_button_map`

Button map for a website: list every button and link (where it goes, size) and flag problems.

**CLI examples:**
```bash
CONTACTS: loads the website you name, then requests each http(s) link it finds (GET only) to check status.
checkVisibility() drops links inside a closed <details> menu: they keep a box but are not shown.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T20 button_map Map clickable buttons"`
- **Run once:** `icm-actuator run "run T20 button map"`
- **Batch:** `icm-actuator batch "run T20 button map"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T20 button map", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
node tools/button_map.cjs
```
