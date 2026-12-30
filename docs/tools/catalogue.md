# T96 — Find Catalogue (`catalogue.py`)

> **Agents & rules** · Search internet finds · Risk: `safe` · Cartridge: `tk_catalogue`

CATALOGUE: every tool, asset source and technique an internet search has found, kept for this and any later project.

**CLI examples:**
```bash
python3 catalogue.py search "game font"      finds that match, best first, with source link and licence
python3 catalogue.py list                    the newest finds
python3 catalogue.py file URL                put one on the toolkit shelf's waiting list, for the owner to approve
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T96 catalogue Search internet finds"`
- **Run once:** `icm-actuator run "run T96 catalogue"`
- **Batch:** `icm-actuator batch "run T96 catalogue"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T96 catalogue", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/catalogue.py
```
