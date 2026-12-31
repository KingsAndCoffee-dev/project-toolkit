# T105 — Deep Reader (`deep_reader.py`)

> **Testing** · Search and read public web pages to learn a topic and find open-source versions · Risk: `safe` · Cartridge: `tk_deep_reader`

DEEP READER: search the web a few pages deep, read the articles, learn the field's own words, then look for open-source versions.

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T105 deep_reader Search and read public web pages to learn a topic and find open-source versions"`
- **Run once:** `icm-actuator run "run T105 deep reader"`
- **Batch:** `icm-actuator batch "run T105 deep reader"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T105 deep reader", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

This is a library used by internet search; it has no command-line entry point. Import it from the tools folder:

```python
import deep_reader

kept, rejected, terms = deep_reader.study("topic to research", [])
```
