# T32 — Lookup Hook (`lookup_hook.py`)

> **Agents & rules** · Search library on lookup · Risk: `safe` · Cartridge: `tk_lookup_hook`

LOOKUP HOOK: your own shelf is checked before a web search is paid for, and every search is kept for next time.

**CLI examples:**
```bash
labeled with its age and whether a person checked it. If it does not help, Claude repeats the same search and it
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T32 lookup_hook Search library on lookup"`
- **Run once:** `icm-actuator run "run T32 lookup hook"`
- **Batch:** `icm-actuator batch "run T32 lookup hook"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T32 lookup hook", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/lookup_hook.py
```
