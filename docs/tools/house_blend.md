# T15 — Roast Master (`house_blend.py`)

> **Agents & rules** · Sync AI-RULES.md to AGENTS/CLAUDE/GEMINI · Risk: `safe` · Cartridge: `tk_house_blend`

HOUSE BLEND: one shared rules file, every AI pointed at it.

**CLI examples:**
```bash
python3 path/to/house_blend.py [--rules AI-RULES.md] [--targets AGENTS.md CLAUDE.md GEMINI.md] [--write]
Without --write it only checks: exit 1 if any target is missing or differs from what AI-RULES.md would produce.
With --write it generates each target file from the rules file. Targets carry a header saying they are generated,
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T15 house_blend Sync AI-RULES.md to AGENTS/CLAUDE/GEMINI"`
- **Run once:** `icm-actuator run "run T15 house blend"`
- **Batch:** `icm-actuator batch "run T15 house blend"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T15 house blend", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/house_blend.py --root .
```
