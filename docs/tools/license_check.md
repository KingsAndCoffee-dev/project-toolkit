# T58 — License Check (`license_check.py`)

> **Security & secrets** · Verify repo license · Risk: `safe` · Cartridge: `tk_license_check`

LICENSE CHECK: verify a project has a LICENSE file and check package.json license.

**CLI examples:**
```bash
python3 tools/license_check.py [--root .] [--allow MIT Apache-2.0 BSD-3-Clause ISC]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T58 license_check Verify repo license"`
- **Run once:** `icm-actuator run "run T58 license check"`
- **Batch:** `icm-actuator batch "run T58 license check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T58 license check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/license_check.py --root .
```
