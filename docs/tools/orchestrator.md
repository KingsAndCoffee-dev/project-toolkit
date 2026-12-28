# T80 — Orchestrator (`orchestrator.py`)

> **Quality gates** · Three word describer · Risk: `safe` · Cartridge: `tk_orchestrator`

ORCHESTRATOR: Hot-Seat Chair manager, headless worker runner, and structured handoff.

**CLI examples:**
```bash
python3 tools/orchestrator.py chair [--set auto|agy|codex|claude|gemini] [--sensitive] [--json]
python3 tools/orchestrator.py run --lane audit --role audit [--ai auto] [--readonly] -- "prompt"
python3 tools/orchestrator.py handoff --to auto [--goal "..."] [--next "..."] [--out _shared/handoff.md]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T80 orchestrator Three word describer"`
- **Run once:** `icm-actuator run "run T80 orchestrator"`
- **Batch:** `icm-actuator batch "run T80 orchestrator"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T80 orchestrator", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/orchestrator.py
```

Check enriched prompts before Gemini dispatch. Keep sensitive runs out of lessons.
