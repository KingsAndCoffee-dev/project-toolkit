# T85 — Skydive Metrics (`skydive_metrics.py`)

> **Testing** · Measure note gains · Risk: `safe` · Cartridge: `tk_skydive_metrics`

SKYDIVE METRICS: local, privacy-preserving baseline tracker for Skydive Markdown task-note efficiency.

**CLI examples:**
```bash
python3 tools/skydive_metrics.py record --task-id auth-fix --mode notes_on [--note-file NOTE.md ...]
python3 tools/skydive_metrics.py report [--root PATH] [--json]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T85 skydive_metrics Measure note gains"`
- **Run once:** `icm-actuator run "run T85 skydive metrics"`
- **Batch:** `icm-actuator batch "run T85 skydive metrics"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T85 skydive metrics", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/skydive_metrics.py report
```

## Measured vs. Estimated & Privacy

- **Measured (paired `task_id`s only):** `prompt_tokens`, `completion_tokens`, `total_tokens`, `turns`, `duration_s`, and `pass_rate`. Omitted runtime fields stay `null` (`missing_runtime_data`); numbers are never invented.
- **Estimated:** `note_tokens_estimate` uses `chars / 4` and is reported separately from measured runtime tokens.
- **Zero network / zero content stored:** reads/writes only `<root>/.toolkit/skydive-metrics.jsonl`; `--note-file` is measured in memory without storing file contents, paths, prompts, or secrets.
