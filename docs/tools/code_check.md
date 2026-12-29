# T93 — Draft Sniffer (`code_check.py`)

> **Security & secrets** · Find risky code in a model draft or diff · Risk: `safe` · Cartridge: `tk_code_check`

CODE CHECK: free look for risky lines in code a model drafted, before you use it.

**CLI examples:**
```bash
python3 code_check.py FILE_OR_FOLDER [...]     whole files
python3 code_check.py -  [--as py|js|html|sh]  text on standard input (a draft or a diff)
python3 code_check.py --diff [REF]             only the lines added since REF (default HEAD), untracked files too
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T93 code_check Find risky code in a model draft or diff"`
- **Run once:** `icm-actuator run "run T93 code check"`
- **Batch:** `icm-actuator batch "run T93 code check"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T93 code check", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/code_check.py
```
