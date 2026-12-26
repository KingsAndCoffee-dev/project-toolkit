# T14 — Hull Inspector (`glb_audit.py`)

> **Web & design** · Audit 3D models · Risk: `safe` · Cartridge: `tk_glb_audit`

3D MODEL CHECK: reads .glb files and says in plain words whether they are light enough for a phone connection.

**CLI examples:**
```bash
glb_audit.py --json PATH     the same facts as JSON
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T14 glb_audit Audit 3D models"`
- **Run once:** `icm-actuator run "run T14 glb audit"`
- **Batch:** `icm-actuator batch "run T14 glb audit"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T14 glb audit", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/glb_audit.py
```
