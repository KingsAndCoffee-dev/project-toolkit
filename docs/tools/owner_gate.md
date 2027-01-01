# T07 — Sidewalk Warden (`owner_gate.py`)

> **Quality gates** · Stop yard shortcuts · Risk: `safe` · Cartridge: `tk_owner_gate`

One owner per capability: fail when a new file bypasses the owner module.

**CLI examples:**
```bash
python3 owner_gate.py check      (run from the project root; the default)
python3 owner_gate.py baseline   record today's bypasses so only NEW ones fail
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T07 owner_gate Stop yard shortcuts"`
- **Run once:** `icm-actuator run "run T07 owner gate"`
- **Batch:** `icm-actuator batch "run T07 owner gate"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T07 owner gate", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/owner_gate.py
```
