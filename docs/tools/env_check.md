# T56 — Env Check (`env_check.py`)

> **Quality gates** · Match .env.example vars · Risk: `safe` · Cartridge: `tk_env_check`

ENV CHECK: verify .env.example documents every env var referenced in code.

**CLI examples:**
```bash
python3 tools/env_check.py [--root .] [--example .env.example]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T56 env_check Match .env.example vars"`
- **Run once:** `icm-actuator run "run T56 env check"`
- **Batch:** `icm-actuator batch "run T56 env check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T56 env check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/env_check.py --root .
```
