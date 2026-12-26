# T64 — A11y Check (`a11y_check.py`)

> **Web & design** · Static HTML a11y audit · Risk: `safe` · Cartridge: `tk_a11y_check`

A11Y CHECK: static HTML check for missing img alt, missing html lang, and unlabeled inputs.

**CLI examples:**
```bash
python3 tools/a11y_check.py FILE.html [FILE2.html ...]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T64 a11y_check Static HTML a11y audit"`
- **Run once:** `icm-actuator run "run T64 a11y check"`
- **Batch:** `icm-actuator batch "run T64 a11y check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T64 a11y check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/a11y_check.py
```
