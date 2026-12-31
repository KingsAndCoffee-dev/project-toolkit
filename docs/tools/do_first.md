# T107 — Do First (`do_first.py`)

> **Agents & rules** · Run read-only checks for a prompt before the assistant sees it · Risk: `safe` · Cartridge: `tk_do_first`

Do first: the prompt hook runs the clear, read-only parts of a prompt before Claude sees it.

**CLI examples:**
```bash
python3 tools/do_first.py "show git status" [folder]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T107 do_first Run read-only checks for a prompt before the assistant sees it"`
- **Run once:** `icm-actuator run "run T107 do first"`
- **Batch:** `icm-actuator batch "run T107 do first"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T107 do first", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/do_first.py "show git status" .
```
