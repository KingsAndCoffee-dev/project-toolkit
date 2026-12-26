# T22 — Design Library (`design_library.py`)

> **Web & design** · Load design profiles · Risk: `safe` · Cartridge: `tk_design_library`

DESIGN LIBRARY: your taste profile and one design profile per project, ready for an AI to use without reading everything.

**CLI examples:**
```bash
python3 tools/design_library.py list                    projects, what each profile costs to load, open questions
python3 tools/design_library.py brief PROJECT            the taste rules plus that one project's profile (what an AI should read)
python3 tools/design_library.py layout PROJECT           layout and placement rules from a project's profile, plus its wireframes
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T22 design_library Load design profiles"`
- **Run once:** `icm-actuator run "run T22 design library"`
- **Batch:** `icm-actuator batch "run T22 design library"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T22 design library", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/design_library.py list
```
