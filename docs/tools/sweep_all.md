# T84 — Repo Sweep (`sweep_all.py`)

> **Quality gates** · Audit every repo · Risk: `safe` · Cartridge: `tk_sweep_all`

Tier-0 cross-repo audit sweep across all active ICM repositories.

**CLI examples:**
```bash
Runs local git status, ICM stage checks, and gate.py across every active repo
under --root (0 cloud tokens) and emits one compact, priority-ranked report.
python3 tools/sweep_all.py [--root ~/Developer] [--full | --no-gate] [--json] [--out report.md]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T84 sweep_all Audit every repo"`
- **Run once:** `icm-actuator run "run T84 sweep all"`
- **Batch:** `icm-actuator batch "run T84 sweep all"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T84 sweep all", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/sweep_all.py
```
