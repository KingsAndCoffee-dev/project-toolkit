# T33 — Material Map (`material_map.py`)

> **Web & design** · Map surface materials · Risk: `safe` · Cartridge: `tk_material_map`

MATERIAL MAP: describe a surface once (colour, metal, roughness, ...) and get the same look for the web, glTF and Blender.

**CLI examples:**
```bash
python3 tools/material_map.py --list                              the built-in starting points
python3 tools/material_map.py --preset brushed-brass              print every format
python3 tools/material_map.py --spec mine.json --format three     one format: three | gltf | blender | css | json
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T33 material_map Map surface materials"`
- **Run once:** `icm-actuator run "run T33 material map"`
- **Batch:** `icm-actuator batch "run T33 material map"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T33 material map", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/material_map.py
```
