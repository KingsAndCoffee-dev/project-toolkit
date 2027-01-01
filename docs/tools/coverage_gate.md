# T62 — Coverage Gate (`coverage_gate.py`)

> **Testing** · Enforce min coverage · Risk: `safe` · Cartridge: `tk_coverage_gate`

COVERAGE GATE: fail if a coverage report JSON drops below a minimum percentage.

**CLI examples:**
```bash
python3 tools/coverage_gate.py coverage.json --min 80
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T62 coverage_gate Enforce min coverage"`
- **Run once:** `icm-actuator run "run T62 coverage gate"`
- **Batch:** `icm-actuator batch "run T62 coverage gate"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T62 coverage gate", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/coverage_gate.py
```
