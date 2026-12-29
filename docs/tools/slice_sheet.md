# T90 — Sheet Slicer: split sheets into separate transparent PNGs (`slice_sheet.py`)

> **Web & design** · Split, cut sheets into separate transparent PNG pieces · Risk: `safe` · Cartridge: `tk_slice_sheet`

Sheet Slicer: cut a transparent PNG sheet into one PNG per item, offline, no model, no tokens.

**CLI examples:**
```bash
python slice_sheet.py FILE_OR_FOLDER... [--out DIR] [--gap 0] [--smallest 150]
sheet. A folder means its *-clean.png files if it has any. Parts closer than --gap pixels stay one item.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T90 slice_sheet Split, cut sheets into separate transparent PNG pieces"`
- **Run once:** `icm-actuator run "run T90 slice sheet"`
- **Batch:** `icm-actuator batch "run T90 slice sheet"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T90 slice sheet", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/slice_sheet.py
```
