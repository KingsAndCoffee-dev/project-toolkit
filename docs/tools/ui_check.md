# T46 — UI Check (`ui_check.py`)

> **Web & design** · Check UI rules in code · Risk: `safe` · Cartridge: `tk_ui_check`

Find UI slop in front-end source. See docs/UI-RULES.md.

**CLI examples:**
```bash
python3 path/to/ui_check.py src [more folders]   (run from your project root)
python3 path/to/ui_check.py src --list           every finding, with how to fix it
python3 path/to/ui_check.py src --update         record lower counts as the new limit
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T46 ui_check Check UI rules in code"`
- **Run once:** `icm-actuator run "run T46 ui check"`
- **Batch:** `icm-actuator batch "run T46 ui check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T46 ui check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/ui_check.py
```
