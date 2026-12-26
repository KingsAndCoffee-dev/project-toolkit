# T12 — Beacon Watch (`network_audit.py`)

> **Security & secrets** · Audit network calls · Risk: `safe` · Cartridge: `tk_network_audit`

NETWORK AUDIT: keeps the promise "only these tools contact a server" true.

**CLI examples:**
```bash
python3 path/to/network_audit.py
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T12 network_audit Audit network calls"`
- **Run once:** `icm-actuator run "run T12 network audit"`
- **Batch:** `icm-actuator batch "run T12 network audit"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T12 network audit", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/network_audit.py
```
