# T41 — Safe Push (`safe_push.py`)

> **Quality gates** · Push only after gate · Risk: `confirm` · Cartridge: `tk_safe_push`

SAFE PUSH: run gate checks, Round-Table check, preview unpushed commits, require typed 'yes', then push.

**CLI examples:**
```bash
python3 path/to/safe_push.py [--branch NAME] [--remote origin] [--gate gate.json] [--fast] [--skip-gate]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T41 safe_push Push only after gate"`
- **Run once:** `icm-actuator run "run T41 safe push"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T41 safe push"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T41 safe push", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/safe_push.py
```
