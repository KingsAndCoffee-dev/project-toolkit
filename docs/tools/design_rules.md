# T23 — Design Rules (`design_rules.py`)

> **Web & design** · Check UI source rules · Risk: `safe` · Cartridge: `tk_design_rules`

Static design-rule check for CSS/TS/TSX source (radius ladder, hard-coded colours,

**CLI examples:**
```bash
gradients, emoji, marketing filler, fonts, native checkboxes, reduced motion).
Adapted from a project-specific design checker. Differences:
be changed with --font. It reads text only and never runs anything it scans.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T23 design_rules Check UI source rules"`
- **Run once:** `icm-actuator run "run T23 design rules"`
- **Batch:** `icm-actuator batch "run T23 design rules"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T23 design rules", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/design_rules.py
```
