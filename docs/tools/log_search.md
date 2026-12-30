# T92 — Log Finder (`log_search.py`)

> **Project structure** · Search work logs, reports and job results for one line · Risk: `safe` · Cartridge: `tk_log_search`

LOG SEARCH: find one line in work logs, reports and job results instead of rereading the files.

**CLI examples:**
```bash
python3 log_search.py "words" [--root DIR] [--limit 8] [--all] [--no-jobs]
Searches WORKLOG*.md and CHANGELOG*.md anywhere under --root, everything under reports/ and research_notes/
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T92 log_search Search work logs, reports and job results for one line"`
- **Run once:** `icm-actuator run "run T92 log search"`
- **Batch:** `icm-actuator batch "run T92 log search"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T92 log search", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/log_search.py
```
