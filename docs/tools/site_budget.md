# T13 — Fuel Gauge (`site_budget.py`)

> **Web & design** · Check page weight · Risk: `safe` · Cartridge: `tk_site_budget`

SITE WEIGHT CHECK: measures a built web page against a phone-connection budget, from the files (no browser, no network).

**CLI examples:**
```bash
site_budget.py DIR --page index.html  one page
site_budget.py DIR --budget my.json   your own numbers (any of the keys below)
Lighthouse timings (LCP, INP, CLS) need a real browser run; this check does not measure them.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T13 site_budget Check page weight"`
- **Run once:** `icm-actuator run "run T13 site budget"`
- **Batch:** `icm-actuator batch "run T13 site budget"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T13 site budget", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/site_budget.py
```
