# T03 — Ratchet Wrench (`lint_ratchet.py`)

> **Quality gates** · Stop lint regressions · Risk: `safe` · Cartridge: `tk_lint_ratchet`

Lint may only improve: fail when any rule reports more than the recorded count.

**CLI examples:**
```bash
python3 path/to/lint_ratchet.py [folder] [--update]
ESLint checks JS/TS, ruff checks Python. A linter is only required when the
.toolkit/lint-baseline.json. --update records lower counts and never raises one.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T03 lint_ratchet Stop lint regressions"`
- **Run once:** `icm-actuator run "run T03 lint ratchet"`
- **Batch:** `icm-actuator batch "run T03 lint ratchet"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T03 lint ratchet", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/lint_ratchet.py
```
