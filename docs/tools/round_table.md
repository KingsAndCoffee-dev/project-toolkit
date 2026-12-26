# T40 — Round Table (`round_table.py`)

> **Agents & rules** · Push or hold for review · Risk: `confirm` · Cartridge: `tk_round_table`

ROUND TABLE: may this work be pushed straight to the main branch, or is it held for review?

**CLI examples:**
```bash
python3 path/to/round_table.py [base]     (run from your project; base defaults to origin/main)
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T40 round_table Push or hold for review"`
- **Run once:** `icm-actuator run "run T40 round table"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T40 round table"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T40 round table", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/round_table.py
```
