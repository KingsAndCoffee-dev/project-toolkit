# T75 — OpenSEO (`openseo_check.py`)

> **Web & design** · Check title, social tags, JSON-LD · Risk: `safe` · Cartridge: `tk_openseo_check`

OPENSEO: local SEO report for title, canonical, social tags, and structured data.

**CLI examples:**
```bash
python3 tools/openseo_check.py URL
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T75 openseo_check Check title, social tags, JSON-LD"`
- **Run once:** `icm-actuator run "run T75 openseo check"`
- **Batch:** `icm-actuator batch "run T75 openseo check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T75 openseo check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/openseo_check.py
```
