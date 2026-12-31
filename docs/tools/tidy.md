# T110 — Tidy Up (`tidy.py`)

> **Project structure** · Sort toolkit items into category Markdown files using a local model · Risk: `safe` · Cartridge: `tk_tidy`

CLEAN UP: sort everything the toolkit holds into category markdown files.

**CLI examples:**
```bash
python project-toolkit/tools/tidy.py --root .
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T110 tidy Sort toolkit items into category Markdown files using a local model"`
- **Run once:** `icm-actuator run "run T110 tidy"`
- **Batch:** `icm-actuator batch "run T110 tidy"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T110 tidy", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/tidy.py --root .
```
