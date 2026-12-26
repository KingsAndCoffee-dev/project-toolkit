# T71 — Equal Access (`equal_access.py`)

> **Web & design** · Scan WCAG 2.2 in a browser · Risk: `safe` · Cartridge: `tk_equal_access`

EQUAL ACCESS: run the IBM accessibility checker on a page URL.

**CLI examples:**
```bash
CONTACTS: loads only the page URL you name, in a local browser, through the installed checker.
python3 tools/equal_access.py URL [--policy WCAG_2_2] [--out DIR]
Needs Node and the accessibility-checker CLI (`achecker`). Does not install it.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T71 equal_access Scan WCAG 2.2 in a browser"`
- **Run once:** `icm-actuator run "run T71 equal access"`
- **Batch:** `icm-actuator batch "run T71 equal access"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T71 equal access", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/equal_access.py
```
