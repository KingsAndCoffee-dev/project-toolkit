# T17 — Live Progress (`activity.py`)

> **Project structure** · Track plan phases · Risk: `confirm` · Cartridge: `tk_activity`

ACTIVITY AND PROGRESS: what the AI and the toolkit are doing, shown live in the window.

**CLI examples:**
```bash
activity.py stages DIR                                 read a build-plan folder (01-name/STAGE.md with output/check.md) into the progress list
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T17 activity Track plan phases"`
- **Run once:** `icm-actuator run "run T17 activity"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T17 activity"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T17 activity", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/activity.py
```
