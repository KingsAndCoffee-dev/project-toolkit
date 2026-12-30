# T91 — Art Blanker: blank button frames and bare icons from labelled art (`art_blank.py`)

> **Web & design** · Remove baked-in text from buttons and panels, strip icon name plates, recolour · Risk: `safe` · Cartridge: `tk_art_blank`

Art Blanker: turn labelled UI art into blank frames and bare icons, offline, no model, no tokens.

**CLI examples:**
```bash
python art_blank.py SPEC.json
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T91 art_blank Remove baked-in text from buttons and panels, strip icon name plates, recolour"`
- **Run once:** `icm-actuator run "run T91 art blank"`
- **Batch:** `icm-actuator batch "run T91 art blank"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T91 art blank", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/art_blank.py
```
