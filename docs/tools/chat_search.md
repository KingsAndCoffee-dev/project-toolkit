# T86 — Chat Search (`chat_search.py`)

> **Quality gates** · Search old chats · Risk: `safe` · Cartridge: `tk_chat_search`

Search old Claude Code chats on this computer for words, newest first.

**CLI examples:**
```bash
python3 chat_search.py "words to find" [how_many]
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T86 chat_search Search old chats"`
- **Run once:** `icm-actuator run "run T86 chat search"`
- **Batch:** `icm-actuator batch "run T86 chat search"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T86 chat search", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/chat_search.py
```
