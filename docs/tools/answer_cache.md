# T19 — Answer Cache (`answer_cache.py`)

> **Agents & rules** · Cache local answers · Risk: `safe` · Cartridge: `tk_answer_cache`

ANSWER CACHE: keep every answer you paid for, so asking again costs nothing.

**CLI examples:**
```bash
python3 answer_cache.py lookup "how do I ..."     stored tools first (library), then saved answers; offline
python3 answer_cache.py get "question"            a saved answer, with its age and whether a person checked it
python3 answer_cache.py put "question" --answer "..." [--source URL] [--kind research] [--ttl 30]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T19 answer_cache Cache local answers"`
- **Run once:** `icm-actuator run "run T19 answer cache"`
- **Batch:** `icm-actuator batch "run T19 answer cache"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T19 answer cache", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/answer_cache.py
```

Match whole tool words. Rank similar answers by freshness, similarity, verification, then recency.
