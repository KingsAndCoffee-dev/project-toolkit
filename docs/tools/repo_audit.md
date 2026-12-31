# T109 — Repo Audit (`repo_audit.py`)

> **Project structure** · Audit local git repositories and optionally refresh the folder map · Risk: `safe` · Cartridge: `tk_repo_audit`

Cross-platform (macOS, Windows, Linux) Guided Autonomy portfolio auditor.

**CLI examples:**
```bash
python3 tools/repo_audit.py --root ~/Developer
python3 tools/repo_audit.py --root ~/Developer --watch
python3 tools/repo_audit.py --root ~/Developer --install-schedule --interval 30
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T109 repo_audit Audit local git repositories and optionally refresh the folder map"`
- **Run once:** `icm-actuator run "run T109 repo audit"`
- **Batch:** `icm-actuator batch "run T109 repo audit"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T109 repo audit", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/repo_audit.py
```
