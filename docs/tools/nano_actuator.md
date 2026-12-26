# T67 — Nano Actuator (`nano_actuator.py`)

> **Agents & rules** · Offload local tasks cleanly · Risk: `safe` · Cartridge: `tk_nano_actuator`

NANO ACTUATOR: bridges Project Toolkit to the local ICM Nano Actuator for 0-cloud-token tasks.

**CLI examples:**
```bash
python3 toolkit/tools/nano_actuator.py status
python3 toolkit/tools/nano_actuator.py preflight
python3 toolkit/tools/nano_actuator.py run "list files in ."
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T67 nano_actuator Offload local tasks cleanly"`
- **Run once:** `icm-actuator run "run T67 nano actuator"`
- **Batch:** `icm-actuator batch "run T67 nano actuator"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T67 nano actuator", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/nano_actuator.py status
```
