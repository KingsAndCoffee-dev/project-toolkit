# T51 — Handoff Note (`handoff_note.py`)

> **Agents & rules** · Draft AI handoff note · Risk: `confirm` · Cartridge: `tk_handoff_note`

HANDOFF NOTE: generate a short AI/human handoff summary from git status, diff, and orchestrator state.

**CLI examples:**
```bash
python3 tools/handoff_note.py [--root .] [--out HANDOFF.md]
python3 tools/handoff_note.py --root . --from gemini --to claude --next "Run gate" --compact
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T51 handoff_note Draft AI handoff note"`
- **Run once:** `icm-actuator run "run T51 handoff note"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T51 handoff note"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T51 handoff note", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/handoff_note.py
```
