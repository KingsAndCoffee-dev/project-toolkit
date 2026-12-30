# T100 — Edge Cleaner (`edge_clean.py`)

> **Web & design** · Clean image edges, outlines, halos · Risk: `safe` · Cartridge: `tk_edge_clean`

Edge Cleaner: crisp, clean edges on transparent PNG artwork, offline, no model, no tokens.

**CLI examples:**
```bash
single-colour outline; check a cut-out has a truly clear (transparent) background. Needs numpy.
python edge_clean.py FILE_OR_FOLDER... [--ink "#101b28"] [--border 4] [--preview]
Writes <name>-clean.png and leaves the original alone. --preview also writes <name>-preview.png on magenta,
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T100 edge_clean Clean image edges, outlines, halos"`
- **Run once:** `icm-actuator run "run T100 edge clean"`
- **Batch:** `icm-actuator batch "run T100 edge clean"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T100 edge clean", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/edge_clean.py
```
