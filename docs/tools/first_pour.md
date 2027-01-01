# T28 — First Pour (`first_pour.py`)

> **Testing** · Run toolkit test suite · Risk: `safe` · Cartridge: `tk_first_pour`

FIRST POUR: run once after copying the toolkit, to confirm it works on this computer.

**CLI examples:**
```bash
python3 path/to/tools/first_pour.py     (on Windows: py path\to\tools\first_pour.py)
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T28 first_pour Run toolkit test suite"`
- **Run once:** `icm-actuator run "run T28 first pour"`
- **Batch:** `icm-actuator batch "run T28 first pour"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T28 first pour", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/first_pour.py
```
