# T24 — Design Scan (`design_scan.py`)

> **Web & design** · Scan UI against profile · Risk: `safe` · Cartridge: `tk_design_scan`

Design multitool: measure a project's UI code, judge it against its design profile, suggest edits.

**CLI examples:**
```bash
python3 design_scan.py PROJECT_FOLDER [--src client/src ...] [--profile NAME] [--dry]
never touched. --dry writes the report only. Report: PROJECT_FOLDER/.toolkit/design-report.md. Stdlib only.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T24 design_scan Scan UI against profile"`
- **Run once:** `icm-actuator run "run T24 design scan"`
- **Batch:** `icm-actuator batch "run T24 design scan"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T24 design scan", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/design_scan.py
```
