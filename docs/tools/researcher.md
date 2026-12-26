# T38 — Researcher (`researcher.py`)

> **Agents & rules** · Find reusable skills · Risk: `safe` · Cartridge: `tk_researcher`

RESEARCHER: looks the internet over for what could help with a task you keep asking for, and files links for your approval.

**CLI examples:**
```bash
python3 researcher.py search "pdf table extraction"        look now and print what it finds (nothing is filed)
python3 researcher.py search "pdf table extraction" --file file the finds as references waiting for your approval
python3 researcher.py run KEY                              what the prompt hook starts in the background for one wish (see gaps.py)
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T38 researcher Find reusable skills"`
- **Run once:** `icm-actuator run "run T38 researcher"`
- **Batch:** `icm-actuator batch "run T38 researcher"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T38 researcher", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/researcher.py
```
