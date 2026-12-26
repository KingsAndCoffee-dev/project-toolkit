# T49 — Token Budget (`token_budget.py`)

> **Agents & rules** · Estimate context tokens · Risk: `safe` · Cartridge: `tk_token_budget`

TOKEN BUDGET: estimate token cost of AI instruction and context files.

**CLI examples:**
```bash
python3 tools/token_budget.py [PATH ...] [--max 4000] [--skills DIR ...]
Exits 1 if total estimated tokens exceed --max.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T49 token_budget Estimate context tokens"`
- **Run once:** `icm-actuator run "run T49 token budget"`
- **Batch:** `icm-actuator batch "run T49 token budget"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T49 token budget", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/token_budget.py --root .
```
