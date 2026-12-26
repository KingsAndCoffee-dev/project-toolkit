# T65 — Asset Budget (`asset_budget.py`)

> **Web & design** · Check image/font sizes · Risk: `safe` · Cartridge: `tk_asset_budget`

ASSET BUDGET: check image, font, and SVG file sizes against a byte budget.

**CLI examples:**
```bash
python3 tools/asset_budget.py [--root .] [--max-kb 500]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T65 asset_budget Check image/font sizes"`
- **Run once:** `icm-actuator run "run T65 asset budget"`
- **Batch:** `icm-actuator batch "run T65 asset budget"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T65 asset budget", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/asset_budget.py --root .
```
