# T39 — Review Trigger (`review_trigger.py`)

> **Quality gates** · Flag high-risk diffs · Risk: `safe` · Cartridge: `tk_review_trigger`

REVIEW TRIGGER: a script, not the AI, decides when a second AI must check the work. Also measures whether it pays.

**CLI examples:**
```bash
python3 path/to/review_trigger.py check [--base origin/main] [--command "rm -rf build"]
python3 path/to/review_trigger.py record --found yes|no [--note TEXT]
python3 path/to/review_trigger.py stats
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T39 review_trigger Flag high-risk diffs"`
- **Run once:** `icm-actuator run "run T39 review trigger"`
- **Batch:** `icm-actuator batch "run T39 review trigger"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T39 review trigger", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/review_trigger.py
```
