# T05 — First Light (`init.py`)

> **Project structure** · Setup new project · Risk: `confirm` · Cartridge: `tk_init`

INIT: set the toolkit up for a project in one command.

**CLI examples:**
```bash
python3 toolkit/tools/init.py [--root .] [--hooks] [--yes] [--force] [--design NAME]
python3 path/to/tools/init.py --install DEST [--profile core|agents|site|all]   (copy the toolkit into DEST/toolkit)
files. --hooks also installs a git pre-commit hook and prints the Claude Code hook settings. Changes nothing outside
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T05 init Setup new project"`
- **Run once:** `icm-actuator run "run T05 init"` (requires explicit `--approve`)
- **Batch:** `icm-actuator batch "run T05 init"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T05 init", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/init.py
```
