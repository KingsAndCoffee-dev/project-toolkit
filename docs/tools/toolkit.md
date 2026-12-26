# T44 — Toolkit CLI (`toolkit.py`)

> **Project structure** · Main toolkit launcher · Risk: `safe` · Cartridge: `tk_toolkit`

TOOLKIT: the one command. Plain words, no jargon, every problem ends with what to do next.

**CLI examples:**
```bash
python3 toolkit.py              show a short menu
python3 toolkit.py setup        get a project ready (asks before it records anything)
python3 toolkit.py check        run every check and explain what it found
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T44 toolkit Main toolkit launcher"`
- **Run once:** `icm-actuator run "run T44 toolkit"`
- **Batch:** `icm-actuator batch "run T44 toolkit"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T44 toolkit", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/toolkit.py
```
