# T02 — Rule Inspector (`instruction_check.py`)

> **Agents & rules** · Check agent instructions · Risk: `safe` · Cartridge: `tk_instruction_check`

Guard the files AI agents obey: unreviewed edits, hidden characters, unsafe directives.

**CLI examples:**
```bash
python3 path/to/instruction_check.py [--update-baseline]     (run from your project root)
Run --update-baseline only after a person has reviewed the changes. Reads tracked instruction files only. Stdlib only.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T02 instruction_check Check agent instructions"`
- **Run once:** `icm-actuator run "run T02 instruction check"`
- **Batch:** `icm-actuator batch "run T02 instruction check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T02 instruction check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/instruction_check.py
```
