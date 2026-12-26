# T08 — Atlas Sync (`folder_map_sync.py`)

> **Project structure** · Update folder map · Risk: `confirm` · Cartridge: `tk_folder_map_sync`

Auto-sync an ICM projects table in a Markdown folder map.

**CLI examples:**
```bash
checks git status and stage check.md pass counts, and updates only the
block between <!-- ICM-AUTO:START --> and <!-- ICM-AUTO:END -->.
python3 path/to/folder_map_sync.py --map FOLDER-MAP.md --root ./projects [--skip NAME ...] [--write]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T08 folder_map_sync Update folder map"`
- **Run once:** `icm-actuator run "run T08 folder map sync"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T08 folder map sync"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T08 folder map sync", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/folder_map_sync.py
```
