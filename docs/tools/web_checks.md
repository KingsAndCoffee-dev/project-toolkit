# T99 — Web Checks (`web_checks.py`)

> **Quality gates** · Three word describer · Risk: `safe` · Cartridge: `tk_web_checks`

WEB CHECKS: run the web checkers on a site folder or URL, and serve as a Claude Code Stop hook.

**CLI examples:**
```bash
python3 tools/web_checks.py FOLDER|URL          quick: design, secrets, drawn page, links
python3 tools/web_checks.py FOLDER|URL --full   also Lighthouse, accessibility, Renderlint
python3 tools/web_checks.py --hook              quick checks when the site changed this turn
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T99 web_checks Three word describer"`
- **Run once:** `icm-actuator run "run T99 web checks"`
- **Batch:** `icm-actuator batch "run T99 web checks"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T99 web checks", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/web_checks.py
```
