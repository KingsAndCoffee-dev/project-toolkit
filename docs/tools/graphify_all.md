# T69 — Map Room (`graphify_all.py`)

> **Project structure** · Refresh all code maps · Risk: `safe` · Cartridge: `tk_graphify_all`

MAP ROOM: refresh or create a graphify code map for every project in a folder.

**CLI examples:**
```bash
python3 tools/graphify_all.py [--root ~/Developer]     run now and print results
python3 tools/graphify_all.py --hook                   run in the background, at most once an hour
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T69 graphify_all Refresh all code maps"`
- **Run once:** `icm-actuator run "run T69 graphify all"`
- **Batch:** `icm-actuator batch "run T69 graphify all"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T69 graphify all", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/graphify_all.py --root .
```
