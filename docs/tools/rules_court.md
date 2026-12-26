# T16 — High Court (`rules_court.py`)

> **Agents & rules** · Vet new rules · Risk: `confirm` · Cartridge: `tk_rules_court`

THE COURT: harvest local AI rules, let multiple AIs vote, crown only unanimous rules.

**CLI examples:**
```bash
python3 path/to/rules_court.py --rules AI-RULES.md [--root .] [--list] [--new]
python3 path/to/rules_court.py --rules AI-RULES.md --apply-votes votes.json
python3 path/to/rules_court.py --rules AI-RULES.md --approve S1,S3
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T16 rules_court Vet new rules"`
- **Run once:** `icm-actuator run "run T16 rules court"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T16 rules court"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T16 rules court", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/rules_court.py
```
