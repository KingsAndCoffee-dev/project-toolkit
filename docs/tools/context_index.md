# T81 — Context Index (`context_index.py`)

> **Project structure** · Local code search · Risk: `safe` · Cartridge: `tk_context_index`

CONTEXT INDEX: local SQLite FTS5 index across active repos' docs, decisions, and graphify symbols.

**CLI examples:**
```bash
python3 tools/context_index.py build [--root DIR] [--db FILE] [--repo NAME]
python3 tools/context_index.py search QUERY [--db FILE] [--repo NAME] [--kind doc|symbol] [--limit 10] [--json]
python3 tools/context_index.py status [--db FILE] [--json]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T81 context_index Local code search"`
- **Run once:** `icm-actuator run "run T81 context index"`
- **Batch:** `icm-actuator batch "run T81 context index"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T81 context index", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/context_index.py
```
