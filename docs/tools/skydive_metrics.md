# Skydive Task-Note Efficiency (`skydive_metrics.py`)

> **Agents & rules** · Measure Skydive Markdown task-note efficiency against a paired baseline · Risk: `safe`

SKYDIVE METRICS: local-only, privacy-preserving tracker comparing paired `notes_off` (baseline) and `notes_on` runs for the same `task_id`.

## CLI Examples

```bash
# 1. Record baseline (notes off) with measured runtime stats
python3 tools/skydive_metrics.py record \
  --task-id auth-fix --mode notes_off --engine claude \
  --prompt-tokens 4200 --completion-tokens 900 --turns 4 --duration-s 18.5 --passed yes

# 2. Record treatment (notes on) with note overhead
python3 tools/skydive_metrics.py record \
  --task-id auth-fix --mode notes_on --engine claude \
  --note-file path/to/task-notes.md \
  --prompt-tokens 3100 --completion-tokens 750 --turns 3 --duration-s 13.2 --passed yes

# 3. View paired comparison report
python3 tools/skydive_metrics.py report
python3 tools/skydive_metrics.py report --json
```

## Measured vs. Estimated

- **Measured (paired `task_id`s only):** `prompt_tokens`, `completion_tokens`, `total_tokens`, `turns`, `duration_s`, and `pass_rate`. Unpaired tasks are excluded from baseline deltas. Omitted runtime fields stay `null` and report `missing_runtime_data` — numbers are never invented.
- **Measured note size:** `note_bytes_measured` and `note_lines_measured` from `--note-file` inputs.
- **Estimated:** `note_tokens_estimate` uses `chars / 4` (not a model-specific tokenizer) and is reported separately from measured runtime tokens.

## Privacy & Limitations

- **Zero network / zero telemetry:** reads and writes only `<root>/.toolkit/skydive-metrics.jsonl`.
- **No content or credentials stored:** `--note-file` is read in memory solely for byte/line/char counts; file contents, file paths, prompts, and secrets are never written to disk.
- **Limitations:** relies on caller-supplied runtime counts (tokens, turns, duration, pass/fail) because `project-toolkit` does not wrap AI CLI runtimes automatically; `note_tokens_estimate` is a `chars / 4` approximation.
