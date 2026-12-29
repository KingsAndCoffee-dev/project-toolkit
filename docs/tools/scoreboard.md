# T83 — AI Scoreboard (`scoreboard.py`)

> **Agents & rules** · Track AI outcomes · Risk: `safe` · Cartridge: `tk_scoreboard`

SCOREBOARD: SQLite performance scoreboard for multi-AI routing (.toolkit/scoreboard.db).

**CLI examples:**
```bash
python3 tools/scoreboard.py record --task-type audit --ai codex --duration-ms 4200 --pass
python3 tools/scoreboard.py best --task-type audit [--min-runs 2] [--json]
python3 tools/scoreboard.py summary [--json]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T83 scoreboard Track AI outcomes"`
- **Run once:** `icm-actuator run "run T83 scoreboard"`
- **Batch:** `icm-actuator batch "run T83 scoreboard"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T83 scoreboard", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/scoreboard.py
```
