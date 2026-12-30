# T101 — Image Batch (`image_batch.py`)

> **Web & design** · GPT/ChatGPT images, concept sheets, UI kits · Risk: `safe` · Cartridge: `tk_image_batch`

Image Batch: draw many images with GPT (Codex) from one prompt file, then clean their edges.

**CLI examples:**
```bash
python image_batch.py PROMPTS.md [--check | --start] [--out images] [--no-clean]
Images already in --out are skipped, so running it again continues. Writes log.txt, gallery.html and DONE.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T101 image_batch GPT/ChatGPT images, concept sheets, UI kits"`
- **Run once:** `icm-actuator run "run T101 image batch"`
- **Batch:** `icm-actuator batch "run T101 image batch"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T101 image batch", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/image_batch.py
```
