# T103 — Worklog Line (`worklog_add.py`)

> **Quality gates** · Add worklog changelog line · Risk: `safe` · Cartridge: `tk_worklog_add`

Add a dated line to the top of the Changelog in WORKLOG.md.

**CLI examples:**
```bash
python3 worklog_add.py "what changed" [path/to/WORKLOG.md]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T103 worklog_add Add worklog changelog line"`
- **Run once:** `icm-actuator run "run T103 worklog add"`
- **Batch:** `icm-actuator batch "run T103 worklog add"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T103 worklog add", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/worklog_add.py
```
