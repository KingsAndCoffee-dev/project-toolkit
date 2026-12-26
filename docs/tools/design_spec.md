# T25 — Design Spec (`design_spec.py`)

> **Web & design** · Compare layout specs · Risk: `confirm` · Cartridge: `tk_design_spec`

DESIGN SPEC: read and compare element maps (what a page is, not just how it looks).

**CLI examples:**
```bash
node tools/element_map.cjs PAGE.html --out spec.json          record a page (needs Playwright)
python3 tools/design_spec.py summary spec.json                 the page as a readable layout: nesting, size, position, key styles
python3 tools/design_spec.py compare BUILT.json REF.json       what your build misses, moves, resizes or restyles against the reference
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T25 design_spec Compare layout specs"`
- **Run once:** `icm-actuator run "run T25 design spec"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T25 design spec"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T25 design spec", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/design_spec.py
```
