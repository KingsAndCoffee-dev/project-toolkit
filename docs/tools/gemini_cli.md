# T30 — Gemini CLI (`gemini_cli.py`)

> **Agents & rules** · Run Gemini helper · Risk: `confirm` · Cartridge: `tk_gemini_cli`

GEMINI CLI: cross-platform Gemini helper with OS secret storage, privacy guard and image confirmation.

**CLI examples:**
```bash
python3 path/to/gemini_cli.py setup                     # store GEMINI_API_KEY safely (never printed)
python3 path/to/gemini_cli.py ask "question"            # quick text answer (or pipe stdin)
python3 path/to/gemini_cli.py research "question"       # web-grounded answer with source links
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T30 gemini_cli Run Gemini helper"`
- **Run once:** `icm-actuator run "run T30 gemini cli"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T30 gemini cli"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T30 gemini cli", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/gemini_cli.py
```
