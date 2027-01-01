# T21 — Called It (`called_it.py`)

> **Quality gates** · Claim and hand off work · Risk: `confirm` · Cartridge: `tk_called_it`

CALLED IT: a shared to-do list for collaborators and their AI agents, kept in GitHub Issues.

**CLI examples:**
```bash
python3 path/to/called_it.py add "Fix the login button"
python3 path/to/called_it.py list
python3 path/to/called_it.py claim 12 --as agent-a
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T21 called_it Claim and hand off work"`
- **Run once:** `icm-actuator run "run T21 called it"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T21 called it"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T21 called it", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/called_it.py
```
