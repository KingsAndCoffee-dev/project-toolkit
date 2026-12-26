# T77 — AI Router (`ai_router.py`)

> **Quality gates** · Route tasks across AIs · Risk: `safe` · Cartridge: `tk_ai_router`

AI ROUTER: route coding, media, and review tasks across Local, Gemini, Claude, and ChatGPT/Codex.

**CLI examples:**
```bash
python3 tools/ai_router.py --task "refactor auth across 5 files"
python3 tools/ai_router.py --task "analyze YouTube tutorial" --json
python3 tools/ai_router.py --review --author claude
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T77 ai_router Route tasks across AIs"`
- **Run once:** `icm-actuator run "run T77 ai router"`
- **Batch:** `icm-actuator batch "run T77 ai router"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T77 ai router", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/ai_router.py --task "<task>"
```
