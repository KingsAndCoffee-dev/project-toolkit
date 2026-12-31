# T80 — Orchestrator (`orchestrator.py`)

> **Quality gates** · Three word describer · Risk: `safe` · Cartridge: `tk_orchestrator`

ORCHESTRATOR: Hot-Seat Chair manager, headless worker runner, and structured handoff.

**CLI examples:**
```bash
python3 tools/orchestrator.py chair [--set auto|agy|codex|claude|gemini] [--sensitive] [--json]
python3 tools/orchestrator.py run --lane audit --role audit [--ai auto] [--readonly] -- "prompt"
python3 tools/orchestrator.py handoff --to auto [--goal "..."] [--next "..."] [--out _shared/handoff.md]
```

--network gives the worker internet access while keeping its write sandbox. For Codex it runs codex exec --sandbox workspace-write -c sandbox_workspace_write.network_access=true. Without --network, nothing changes. Codex read-only mode (including --readonly and --role research) has no network setting, so --network with it is refused for Codex. Claude, Antigravity, Gemini and Grok Build are not network-sandboxed by ai-dispatch; --network prints a note and leaves their command unchanged.

Set AI_DISPATCH_STATE_DIR=<folder> to write the run record to <folder>/orchestrator.json only, instead of ~/.config/project-toolkit/orchestrator.json and the repo's _shared/orchestrator.json.

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T80 orchestrator Three word describer"`
- **Run once:** `icm-actuator run "run T80 orchestrator"`
- **Batch:** `icm-actuator batch "run T80 orchestrator"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T80 orchestrator", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/orchestrator.py
```
