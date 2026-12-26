# T10 — Orbit Matrix (`ocr_matrix_template.py`)

> **Testing** · Test across settings · Risk: `safe` · Cartridge: `tk_ocr_matrix_template`

Template: run one check across a matrix of settings, on every OS. Copy into a test folder.

**CLI examples:**
```bash
Needs numpy, opencv-python and pytest. Replace `make_engines` with your own readers.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T10 ocr_matrix_template Test across settings"`
- **Run once:** `icm-actuator run "run T10 ocr matrix template"`
- **Batch:** `icm-actuator batch "run T10 ocr matrix template"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T10 ocr matrix template", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/ocr_matrix_template.py
```
