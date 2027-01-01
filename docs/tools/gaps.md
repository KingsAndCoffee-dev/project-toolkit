# T29 — Wish Tracker (`gaps.py`)

> **Agents & rules** · Log missing tool wishes · Risk: `confirm` · Cartridge: `tk_gaps`

GAPS: what you keep asking for that nothing stored can answer. The shopping list for the library.

**CLI examples:**
```bash
python3 gaps.py list              the open wishes, most asked first
python3 gaps.py dismiss KEY       a person says "not needed"
python3 gaps.py clear             forget them all
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T29 gaps Log missing tool wishes"`
- **Run once:** `icm-actuator run "run T29 gaps"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T29 gaps"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T29 gaps", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/gaps.py
```
