# T106 — Design Pick (`design_pick.py`)

> **Web & design** · List, find and copy a design guide from a local collection · Risk: `safe` · Cartridge: `tk_design_pick`

DESIGN PICK: point a screen task, or a new project, at one DESIGN.md from your local collection.

**CLI examples:**
```bash
python3 tools/design_pick.py list
python3 tools/design_pick.py find dark dashboard for developers
python3 tools/design_pick.py use linear.app --root path/to/project   # copies it in; never overwrites
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T106 design_pick List, find and copy a design guide from a local collection"`
- **Run once:** `icm-actuator run "run T106 design pick"`
- **Batch:** `icm-actuator batch "run T106 design pick"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T106 design pick", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/design_pick.py list
```
