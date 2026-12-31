# T104 — Idle Convo Audit (`idle_convo_audit.py`)

> **Quality gates** · Find dropped chats · Risk: `safe` · Cartridge: `tk_idle_convo_audit`

IDLE-CONVO-AUDIT (T104): zero-token detector for idle Antigravity conversations that stopped without a final response.

A conversation is flagged when its transcript does not end with a non-empty `PLANNER_RESPONSE` whose status is `DONE`, or when the user's last message came after the last reply. The tool reads transcripts from `~/.gemini/antigravity/brain/<id>/.system_generated/logs/transcript.jsonl`. When `ANTIGRAVITY_LS_ADDRESS` and `ANTIGRAVITY_CSRF_TOKEN` are set, it lists non-archived conversations through the local ConversationService and checks only idle ones; otherwise it scans the transcripts on disk.

It skips the current conversation (`ANTIGRAVITY_CONVERSATION_ID`), dismissed conversations, conversations whose title starts with "close me", transcripts without a user request, and canceled conversations that ended on a generic step.

**CLI examples:**
```bash
python3 tools/idle_convo_audit.py
python3 tools/idle_convo_audit.py --min-idle-min 30 --max-age-days 7 --json
python3 tools/idle_convo_audit.py --sync-todo --todo-file ~/AI-TODO.md
python3 tools/idle_convo_audit.py --dismiss 1a2b3c4d
```

## Flags

| Flag | Default | Description |
|---|---|---|
| `--min-idle-min MINUTES` | `15` | Minimum time since the transcript last changed before a conversation is flagged. |
| `--max-age-days DAYS` | `14` | Only check conversations updated within this many days. |
| `--sync-todo` | off | Sync the flagged conversations into the `## Dropped Chats (Auto-Detected)` section of the to-do file. |
| `--todo-file PATH` | `~/AI-TODO.md` | To-do file used by `--sync-todo`. The file must already exist. |
| `--dismiss ID [ID ...]` | — | Permanently ignore conversations by full ID or 8-character prefix, then exit. Saved to `~/.cache/agent-monitor/dismissed-convos.json`. |
| `--json` | off | Print JSON instead of text. |
| `-h`, `--help` | — | Show the help message. |

## Output

Without `--json`, the tool prints a count followed by one line per flagged conversation, newest first:

```text
Dropped idle chats (last 14d, idle >=15m): 1
- [2026-01-15] Example conversation (1a2b3c4d) — missing_reply_after_user
```

The reason is one of `missing_reply_after_user` (no reply after the last user message), `ended_on_<type>` (the last transcript entry is not a planner response), `status_<status>` (the last response is not done), or `empty_reply` (the last response is empty).

With `--json`, the output is an object with `count`, `added`, `removed`, and `dropped`. Each item in `dropped` has `id`, `short_id`, `title`, `date`, `mtime`, `reason`, and `last_user` (up to 100 characters of the last user message).

`--sync-todo` replaces that section of the to-do file with the current list, removes the section when nothing is flagged, and adds a line such as `AI-TODO sync: +1 added, -0 removed`. `--dismiss` prints how many conversations were dismissed. By default the tool only reads local files; it does not call any cloud service. The exit code is 0 whether or not any conversation is flagged.

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T104 idle_convo_audit Find dropped chats"`
- **Run once:** `icm-actuator run "run T104 idle convo audit"`
- **Batch:** `icm-actuator batch "run T104 idle convo audit"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T104 idle convo audit", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/idle_convo_audit.py
```
