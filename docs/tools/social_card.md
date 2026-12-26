# T68 — Social Card (`social_card.py`)

> **Web & design** · Make social preview cards · Risk: `safe` · Cartridge: `tk_social_card`

Generic social/OG card SVG+HTML generator (no product-specific bleed).

**CLI examples:**
```bash
python3 social_card.py --name "Business Name" --tagline "Tagline" --accent "#B84A27" --out card.svg
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T68 social_card Make social preview cards"`
- **Run once:** `icm-actuator run "run T68 social card"`
- **Batch:** `icm-actuator batch "run T68 social card"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T68 social card", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/social_card.py
```
