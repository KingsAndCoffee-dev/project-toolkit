# T94 — Outgoing Filter (`outgoing.py`)

> **Security & secrets** · Filter search keywords · Risk: `safe` · Cartridge: `tk_outgoing`

OUTGOING: the one gate for words that leave this PC, and the ways to phrase a search for one ask.

**CLI examples:**
```bash
python3 outgoing.py "compare the game menus"      show what would be sent, for each way of asking
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T94 outgoing Filter search keywords"`
- **Run once:** `icm-actuator run "run T94 outgoing"`
- **Batch:** `icm-actuator batch "run T94 outgoing"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T94 outgoing", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/outgoing.py
```
