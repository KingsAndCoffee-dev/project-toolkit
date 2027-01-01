# T09 — Star Chart (`icm_layers.py`)

> **Project structure** · Layer ICM folders · Risk: `safe` · Cartridge: `tk_icm_layers`

Layer an ICM folder: short INDEX -> one router per area -> workflow. Checks nothing is unlisted.

**CLI examples:**
```bash
python3 icm_layers.py build   (run from the project root)
python3 icm_layers.py check
"workflows": {"icm/foo": {"status": "active", "area": "worker", "kind": "staged"}},
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T09 icm_layers Layer ICM folders"`
- **Run once:** `icm-actuator run "run T09 icm layers"`
- **Batch:** `icm-actuator batch "run T09 icm layers"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T09 icm layers", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/icm_layers.py
```
