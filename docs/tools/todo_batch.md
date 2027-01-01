# T43 — Todo Batch (`todo_batch.py`)

> **Project structure** · Run AI-TODO batches · Risk: `confirm` · Cartridge: `tk_todo_batch`

TODO BATCH: run a JSON batch of local tasks idempotently and prune finished lines from a TODO file.

**CLI examples:**
```bash
python3 path/to/todo_batch.py tasks.json [--todo TODO.md] [--stop-fast] [--dry-run] [--force]
{"name": "lint", "run": ["python3", "tools/tree_check.py"], "cwd": ".", "timeout": 120, "todo_match": "text in TODO.md"}
A matching line in --todo is removed ONLY after its task succeeds (exit code 0).
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T43 todo_batch Run AI-TODO batches"`
- **Run once:** `icm-actuator run "run T43 todo batch"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T43 todo batch"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T43 todo batch", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/todo_batch.py
```
