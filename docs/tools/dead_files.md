# T54 — Dead Files (`dead_files.py`)

> **Project structure** · Find empty files/dirs · Risk: `safe` · Cartridge: `tk_dead_files`

DEAD FILES: find empty directories and zero-byte files in a project (read-only).

**CLI examples:**
```bash
python3 tools/dead_files.py [--root .]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T54 dead_files Find empty files/dirs"`
- **Run once:** `icm-actuator run "run T54 dead files"`
- **Batch:** `icm-actuator batch "run T54 dead files"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T54 dead files", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/dead_files.py --root .
```
