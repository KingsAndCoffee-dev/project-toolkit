# T74 — Linkinator (`linkinator_check.py`)

> **Web & design** · Crawl live page links · Risk: `safe` · Cartridge: `tk_linkinator_check`

LINKINATOR: crawl a page and check live links, including http(s).

**CLI examples:**
```bash
python3 tools/linkinator_check.py URL
Needs Node and the linkinator CLI. Does not install it. Markdown-only checks stay in link_check.py.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T74 linkinator_check Crawl live page links"`
- **Run once:** `icm-actuator run "run T74 linkinator check"`
- **Batch:** `icm-actuator batch "run T74 linkinator check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T74 linkinator check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/linkinator_check.py
```
