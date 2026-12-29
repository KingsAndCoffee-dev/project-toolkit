# T88 — Other PC (`msi_run.py`)

> **Quality gates** · Run command on MSI laptop · Risk: `safe` · Cartridge: `tk_msi_run`

Run a PowerShell command on the other computer (MSI) over the existing SSH link and show the output.

**CLI examples:**
```bash
python3 msi_run.py "Get-Process ollama" [ssh_host]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T88 msi_run Run command on MSI laptop"`
- **Run once:** `icm-actuator run "run T88 msi run"`
- **Batch:** `icm-actuator batch "run T88 msi run"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T88 msi run", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/msi_run.py
```
