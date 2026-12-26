# T66 — Link Check (`link_check.py`)

> **Web & design** · Verify local MD links · Risk: `safe` · Cartridge: `tk_link_check`

LINK CHECK: verify local Markdown links point to existing files.

**CLI examples:**
```bash
python3 tools/link_check.py [--root .]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T66 link_check Verify local MD links"`
- **Run once:** `icm-actuator run "run T66 link check"`
- **Batch:** `icm-actuator batch "run T66 link check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T66 link check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/link_check.py --root .
```
