# T42 — Toolkit Stats (`stats.py`)

> **Project structure** · Show usage statistics · Risk: `safe` · Cartridge: `tk_stats`

STATS: is the library actually saving anything? One honest page of numbers.

**CLI examples:**
```bash
python3 stats.py [--root PATH] [--json]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T42 stats Show usage statistics"`
- **Run once:** `icm-actuator run "run T42 stats"`
- **Batch:** `icm-actuator batch "run T42 stats"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T42 stats", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/stats.py
```
