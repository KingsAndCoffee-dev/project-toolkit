# T36 — Prompt Hook (`prompt_hook.py`)

> **Agents & rules** · Match library on prompt · Risk: `safe` · Cartridge: `tk_prompt_hook`

PROMPT HOOK: every new prompt starts with your own shelf already checked, and nobody has to mention it.

**CLI examples:**
```bash
what Claude sees, labeled with its age and whether a person checked it. If nothing fits, it says nothing at all.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T36 prompt_hook Match library on prompt"`
- **Run once:** `icm-actuator run "run T36 prompt hook"`
- **Batch:** `icm-actuator batch "run T36 prompt hook"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T36 prompt hook", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/prompt_hook.py
```
