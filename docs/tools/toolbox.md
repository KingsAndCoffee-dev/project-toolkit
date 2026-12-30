# T102 — Toolbox (`toolbox.py`)

> **Quality gates** · Find and run tools · Risk: `safe` · Cartridge: `tk_toolbox`

TOOLBOX: find and run every toolkit tool, and keep what an assistant wrote as a tool for next time.

**CLI examples:**
```bash
python3 toolbox.py find "count lines per file type"
python3 toolbox.py run NAME [args...]          read-only tools; --changes for ones that write, send or delete
python3 toolbox.py capture TRANSCRIPT.jsonl    reusable scripts become tools, the rest are listed with a reason
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T102 toolbox Find and run tools"`
- **Run once:** `icm-actuator run "run T102 toolbox"`
- **Batch:** `icm-actuator batch "run T102 toolbox"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T102 toolbox", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/toolbox.py
```
