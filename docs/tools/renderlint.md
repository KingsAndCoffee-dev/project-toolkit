# T72 — Renderlint (`renderlint.py`)

> **Web & design** · Check drawn contrast and overflow · Risk: `safe` · Cartridge: `tk_renderlint`

RENDERLINT: check the drawn page for contrast, overflow, overlap, and small text.

**CLI examples:**
```bash
CONTACTS: loads only the page URL you name, in a local browser, through the installed checker.
python3 tools/renderlint.py URL [--out DIR]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T72 renderlint Check drawn contrast and overflow"`
- **Run once:** `icm-actuator run "run T72 renderlint"`
- **Batch:** `icm-actuator batch "run T72 renderlint"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T72 renderlint", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/renderlint.py
```
