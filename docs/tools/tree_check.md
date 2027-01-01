# T01 — Tree Bouncer (`tree_check.py`)

> **Quality gates** · Catch stray files · Risk: `safe` · Cartridge: `tk_tree_check`

Before a commit: conflict markers, whitespace damage, and stray or secret-looking new files.

**CLI examples:**
```bash
python3 path/to/tree_check.py     (run from your project root)
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T01 tree_check Catch stray files"`
- **Run once:** `icm-actuator run "run T01 tree check"`
- **Batch:** `icm-actuator batch "run T01 tree check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T01 tree check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/tree_check.py
```
