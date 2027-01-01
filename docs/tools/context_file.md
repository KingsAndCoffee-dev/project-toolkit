# T98 — Context File (`context_file.py`)

> **Agents & rules** · Keep big prompt context · Risk: `safe` · Cartridge: `tk_context_file`

CONTEXT FILE: keep a big prompt word for word in its project, with every ask, who does it, and what searching found.

**CLI examples:**
```bash
python3 context_file.py list              the context files of this project, and how their searches went
python3 context_file.py run JOB.json      what the prompt hook starts in the background (one internet search job)
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T98 context_file Keep big prompt context"`
- **Run once:** `icm-actuator run "run T98 context file"`
- **Batch:** `icm-actuator batch "run T98 context file"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T98 context file", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/context_file.py
```
