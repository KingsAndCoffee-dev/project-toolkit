# T53 — Changelog Gen (`changelog_gen.py`)

> **Project structure** · Draft changelog entries · Risk: `confirm` · Cartridge: `tk_changelog_gen`

CHANGELOG GEN: draft a Markdown changelog section from recent git commits.

**CLI examples:**
```bash
python3 tools/changelog_gen.py [--root .] [--limit 20]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T53 changelog_gen Draft changelog entries"`
- **Run once:** `icm-actuator run "run T53 changelog gen"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T53 changelog gen"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T53 changelog gen", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/changelog_gen.py --root .
```
