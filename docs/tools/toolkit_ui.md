# T45 — Toolkit UI (`toolkit_ui.py`)

> **Project structure** · Local browser dashboard · Risk: `confirm` · Cartridge: `tk_toolkit_ui`

TOOLKIT WINDOW: a point-and-click page for people who do not use a terminal.

**CLI examples:**
```bash
python3 toolkit_ui.py [--folder PATH] [--no-browser]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T45 toolkit_ui Local browser dashboard"`
- **Run once:** `icm-actuator run "run T45 toolkit ui"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T45 toolkit ui"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T45 toolkit ui", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/toolkit_ui.py
```
