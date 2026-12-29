# T50 — Context Pack (`context_pack.py`)

> **Agents & rules** · Bundle files for AI · Risk: `safe` · Cartridge: `tk_context_pack`

CONTEXT PACK: bundle selected files or query-matched slices into one clean Markdown context block.

**CLI examples:**
```bash
python3 tools/context_pack.py FILE [FILE ...] [--max-bytes 60000]
python3 tools/context_pack.py --query "task" [--repo NAME] [--kind doc|symbol] [--max-bytes 24000]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T50 context_pack Bundle files for AI"`
- **Run once:** `icm-actuator run "run T50 context pack"`
- **Batch:** `icm-actuator batch "run T50 context pack"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T50 context pack", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/context_pack.py
```
