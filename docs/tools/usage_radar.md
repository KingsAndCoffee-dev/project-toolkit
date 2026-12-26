# T79 — Usage Radar (`usage_radar.py`)

> **Quality gates** · Three word describer · Risk: `safe` · Cartridge: `tk_usage_radar`

USAGE RADAR: zero-token live quota & cooldown aggregator across AI providers.

**CLI examples:**
```bash
python3 tools/usage_radar.py [--json]
python3 tools/usage_radar.py --pick-chair [--sensitive] [--json]
python3 tools/usage_radar.py --cooldown claude --minutes 30 --reason "429 limit"
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T79 usage_radar Three word describer"`
- **Run once:** `icm-actuator run "run T79 usage radar"`
- **Batch:** `icm-actuator batch "run T79 usage radar"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T79 usage radar", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/usage_radar.py
```
