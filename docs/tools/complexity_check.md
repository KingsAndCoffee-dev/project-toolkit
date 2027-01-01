# T55 — Complexity Check (`complexity_check.py`)

> **Quality gates** · Flag oversized functions · Risk: `safe` · Cartridge: `tk_complexity_check`

COMPLEXITY CHECK: flag oversized source files and overly long functions.

**CLI examples:**
```bash
python3 tools/complexity_check.py [--root .] [--max-lines 400] [--max-func 80]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T55 complexity_check Flag oversized functions"`
- **Run once:** `icm-actuator run "run T55 complexity check"`
- **Batch:** `icm-actuator batch "run T55 complexity check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T55 complexity check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/complexity_check.py --root .
```
