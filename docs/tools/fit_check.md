# T108 — Fit Check (`fit_check.js`)

> **Web & design** · Find covered, clipped, spilling or undersized elements on a web page · Risk: `safe` · Cartridge: `tk_fit_check`

Runs in a web page and lists buttons and text that are covered, cut off or spilling, including inside shadow roots. It also reports stretched images, tiny text, tiny icons and cramped buttons.

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T108 fit_check Find covered, clipped, spilling or undersized elements on a web page"`
- **Run once:** `icm-actuator run "run T108 fit check"`
- **Batch:** `icm-actuator batch "run T108 fit check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T108 fit check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
node tools/screenshot.cjs http://localhost:3000 --fit
```

The results are saved to fit.json with the screenshots.
