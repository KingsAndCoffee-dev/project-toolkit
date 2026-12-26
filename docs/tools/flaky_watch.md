# T61 — Flaky Watch (`flaky_watch.py`)

> **Testing** · Re-run tests for flakes · Risk: `safe` · Cartridge: `tk_flaky_watch`

FLAKY WATCH: re-run a test command N times to catch intermittent failures.

**CLI examples:**
```bash
python3 tools/flaky_watch.py --runs 3 -- python3 -m unittest
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T61 flaky_watch Re-run tests for flakes"`
- **Run once:** `icm-actuator run "run T61 flaky watch"`
- **Batch:** `icm-actuator batch "run T61 flaky watch"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T61 flaky watch", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/flaky_watch.py
```
