# T04 — Airlock Gate (`gate.py`)

> **Quality gates** · Run project checks · Risk: `safe` · Cartridge: `tk_gate`

Run every check listed in gate.json, one line each. Full logs go to .toolkit/logs/.

**CLI examples:**
```bash
python3 path/to/gate.py [gate.json] [--fast] [--json] [step_name ...]  (run from your project root)
python3 path/to/gate.py --mode plan --plan-file PLAN.md [--json]       (verify local path refs in a plan)
Pass --fast to run only steps marked "fast": true (or tagged "fast") for a quick inner-loop check.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T04 gate Run project checks"`
- **Run once:** `icm-actuator run "run T04 gate"`
- **Batch:** `icm-actuator batch "run T04 gate"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T04 gate", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/gate.py --fast
```
