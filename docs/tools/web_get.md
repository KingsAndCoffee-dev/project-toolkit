# T95 — Polite Fetch (`web_get.py`)

> **Agents & rules** · Fetch with retry limits · Risk: `safe` · Cartridge: `tk_web_get`

WEB GET: one polite, read-only fetch, shared by every chat and job on this PC.

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T95 web_get Fetch with retry limits"`
- **Run once:** `icm-actuator run "run T95 web get"`
- **Batch:** `icm-actuator batch "run T95 web get"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T95 web get", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/web_get.py
```
