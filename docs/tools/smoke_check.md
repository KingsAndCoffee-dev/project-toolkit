# T63 — Smoke Check (`smoke_check.py`)

> **Testing** · Fast CLI smoke check · Risk: `safe` · Cartridge: `tk_smoke_check`

SMOKE CHECK: run a fast command check and verify exit code and expected output.

**CLI examples:**
```bash
python3 tools/smoke_check.py --expect "ok" -- python3 -c "print('ok')"
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T63 smoke_check Fast CLI smoke check"`
- **Run once:** `icm-actuator run "run T63 smoke check"`
- **Batch:** `icm-actuator batch "run T63 smoke check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T63 smoke check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/smoke_check.py
```
