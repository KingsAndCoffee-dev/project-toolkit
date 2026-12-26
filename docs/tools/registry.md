# T37 — Tool Registry (`registry.py`)

> **Project structure** · Manage toolkit registry · Risk: `safe` · Cartridge: `tk_registry`

Toolkit Registry: permanent IDs, menu, scaffold, split flow, doctor, and undo. Stdlib only.

**CLI examples:**
```bash
python3 registry.py menu [--add]        Browse or add tools to .toolkit.json
python3 registry.py find "query"        Search tools offline
python3 registry.py guide ID            Show ICM-actuator Markdown guide for a tool
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T37 registry Manage toolkit registry"`
- **Run once:** `icm-actuator run "run T37 registry"`
- **Batch:** `icm-actuator batch "run T37 registry"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T37 registry", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/registry.py doctor
```
