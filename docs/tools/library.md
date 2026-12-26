# T06 — Star Archive (`library.py`)

> **Agents & rules** · Offline tool shelf · Risk: `safe` · Cartridge: `tk_library`

LIBRARY: a small shelf of tools you fetched once, vetted, and pinned, so they run offline and cost no tokens.

**CLI examples:**
```bash
CONTACTS: only `add --url` reaches the network (https only, size-capped). Everything else works offline.
python3 library.py add NAME --url https://... --licence MIT --summary "use when ..." --run "python3 {dir}/tool.py"
python3 library.py add NAME --from-folder PATH ...      (no network: copy a folder you already have)
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T06 library Offline tool shelf"`
- **Run once:** `icm-actuator run "run T06 library"`
- **Batch:** `icm-actuator batch "run T06 library"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T06 library", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/library.py list
```
