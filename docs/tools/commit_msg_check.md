# T57 — Commit Check (`commit_msg_check.py`)

> **Quality gates** · Validate commit style · Risk: `safe` · Cartridge: `tk_commit_msg_check`

COMMIT MSG CHECK: validate commit messages against conventional style.

**CLI examples:**
```bash
python3 tools/commit_msg_check.py "feat: add settings panel"
python3 tools/commit_msg_check.py --file .git/COMMIT_EDITMSG
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T57 commit_msg_check Validate commit style"`
- **Run once:** `icm-actuator run "run T57 commit msg check"`
- **Batch:** `icm-actuator batch "run T57 commit msg check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T57 commit msg check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/commit_msg_check.py
```
