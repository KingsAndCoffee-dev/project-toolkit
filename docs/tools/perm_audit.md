# T60 — Perm Audit (`perm_audit.py`)

> **Security & secrets** · Flag world-writable files · Risk: `safe` · Cartridge: `tk_perm_audit`

PERM AUDIT: flag world-writable files (0o777 / o+w) in a project tree.

**CLI examples:**
```bash
python3 tools/perm_audit.py [--root .]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T60 perm_audit Flag world-writable files"`
- **Run once:** `icm-actuator run "run T60 perm audit"`
- **Batch:** `icm-actuator batch "run T60 perm audit"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T60 perm audit", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/perm_audit.py --root .
```
