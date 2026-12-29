# T87 — Queue Reader (`queue_jobs.py`)

> **Quality gates** · Read job queue · Risk: `safe` · Cartridge: `tk_queue_jobs`

Show the latest jobs in the DSM queue: state, which computer ran it, error.

**CLI examples:**
```bash
python3 queue_jobs.py [how_many | job_id_with_hash like '#62']
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T87 queue_jobs Read job queue"`
- **Run once:** `icm-actuator run "run T87 queue jobs"`
- **Batch:** `icm-actuator batch "run T87 queue jobs"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T87 queue jobs", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/queue_jobs.py
```
