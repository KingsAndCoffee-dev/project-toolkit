# T82 — Lessons Memory (`lessons.py`)

> **Agents & rules** · Remember past fixes · Risk: `safe` · Cartridge: `tk_lessons`

LESSONS: persistent failure/fix memory and repeated-win detector (.toolkit/lessons.jsonl).

**CLI examples:**
```bash
python3 tools/lessons.py add --task "build ios" --failure "missing cert" --fix "run fastlane match"
python3 tools/lessons.py find "ios build cert" [--limit 3] [--json]
python3 tools/lessons.py record-win --pattern "lint:local" --summary "ran ruff + gate"
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T82 lessons Remember past fixes"`
- **Run once:** `icm-actuator run "run T82 lessons"`
- **Batch:** `icm-actuator batch "run T82 lessons"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T82 lessons", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/lessons.py
```
