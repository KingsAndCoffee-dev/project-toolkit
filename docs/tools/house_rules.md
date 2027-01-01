# T31 — House Rules (`house_rules.py`)

> **Agents & rules** · GitHub collaborator permissions checklist · Risk: `confirm` · Cartridge: `tk_house_rules`

HOUSE RULES: ask a project admin what a new collaborator may do, as yes/no questions on a GitHub issue.

**CLI examples:**
```bash
python3 path/to/house_rules.py ask NEWUSER    opens the question list
python3 path/to/house_rules.py read 12        shows the answers
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T31 house_rules GitHub collaborator permissions checklist"`
- **Run once:** `icm-actuator run "run T31 house rules"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T31 house rules"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T31 house rules", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/house_rules.py
```
