# T89 — Contact Sheet (`contact_sheet.py`)

> **Quality gates** · Contact sheet of pictures · Risk: `safe` · Cartridge: `tk_contact_sheet`

Put many pictures from a folder into one labelled contact sheet PNG, to check them all in one look.

**CLI examples:**
```bash
python3 contact_sheet.py FOLDER [out.png] [columns]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T89 contact_sheet Contact sheet of pictures"`
- **Run once:** `icm-actuator run "run T89 contact sheet"`
- **Batch:** `icm-actuator batch "run T89 contact sheet"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T89 contact sheet", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/contact_sheet.py
```
