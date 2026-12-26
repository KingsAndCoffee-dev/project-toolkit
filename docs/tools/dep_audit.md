# T52 — Dep Audit (`dep_audit.py`)

> **Project structure** · Flag unpinned deps · Risk: `safe` · Cartridge: `tk_dep_audit`

DEP AUDIT: check package.json and requirements.txt for unpinned dependencies.

**CLI examples:**
```bash
python3 tools/dep_audit.py [--root .]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T52 dep_audit Flag unpinned deps"`
- **Run once:** `icm-actuator run "run T52 dep audit"`
- **Batch:** `icm-actuator batch "run T52 dep audit"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T52 dep audit", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/dep_audit.py --root .
```
