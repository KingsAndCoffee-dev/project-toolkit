# T59 — PII Scan (`pii_scan.py`)

> **Security & secrets** · Catch personal paths/emails · Risk: `safe` · Cartridge: `tk_pii_scan`

PII SCAN: catch hardcoded personal paths, emails, and private home directories before publish.

**CLI examples:**
```bash
python3 tools/pii_scan.py [--root .]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T59 pii_scan Catch personal paths/emails"`
- **Run once:** `icm-actuator run "run T59 pii scan"`
- **Batch:** `icm-actuator batch "run T59 pii scan"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T59 pii scan", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/pii_scan.py --root .
```
