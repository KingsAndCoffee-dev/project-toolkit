# T48 — Toolkit Settings (`settings.py`)

> **Project structure** · Manage user preferences · Risk: `confirm` · Cartridge: `tk_settings`

SETTINGS: manage user preferences for the Project Toolkit CLI and Web UI.

**CLI examples:**
```bash
python3 tools/settings.py show
python3 tools/settings.py get updates.mode
python3 tools/settings.py set updates.mode notify
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T48 settings Manage user preferences"`
- **Run once:** `icm-actuator run "run T48 settings"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T48 settings"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T48 settings", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/settings.py
```
