# T73 — Lighthouse CI (`lighthouse_ci.py`)

> **Web & design** · Lab performance and SEO scores · Risk: `safe` · Cartridge: `tk_lighthouse_ci`

LIGHTHOUSE CI: lab scores for performance, accessibility, best practices, and SEO.

**CLI examples:**
```bash
python3 tools/lighthouse_ci.py URL [--out DIR]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T73 lighthouse_ci Lab performance and SEO scores"`
- **Run once:** `icm-actuator run "run T73 lighthouse ci"`
- **Batch:** `icm-actuator batch "run T73 lighthouse ci"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T73 lighthouse ci", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/lighthouse_ci.py
```
