# T35 — Merge Check (`merge_check.py`)

> **Quality gates** · Verify branch before merge · Risk: `confirm` · Cartridge: `tk_merge_check`

MERGE CHECK: merge your branch onto a target branch in a test branch, run gate.py, log the result.

**CLI examples:**
```bash
python3 path/to/merge_check.py --base main [--ours feature] [--extra "fix/*"] [--setup "npm ci"]
Never pushes. Aborts cleanly on conflict. Writes a dated summary to --log (default .toolkit/merge-log.md).
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T35 merge_check Verify branch before merge"`
- **Run once:** `icm-actuator run "run T35 merge check"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T35 merge check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T35 merge check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/merge_check.py
```
