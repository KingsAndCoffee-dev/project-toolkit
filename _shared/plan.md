# project-toolkit — Shared Plan & Decisions

Canonical home for lasting architectural and project decisions.

## Active Decisions
- 2026-12-24: The agent guard lets AIs edit worktree code, plan files and their own memory. Rule and settings files always ask a person.
- 2026-12-24: Every change to this repo goes through a pull request. Never push straight to `main`.
- 2026-12-25: 4-tier Multi-AI + GitHub workflow established (`ai_router.py` / `ai-dispatch`, compact `handoff_note.py`, `safe_push.py` + `ROUND-TABLE.md`, `reusable-gate.yml`, `workflow-doctor`). Tier 3 uses ChatGPT subscription (`codex`) paced by `codex-usage` at 70%; `codex-azure` is temporary overflow only until Jan 5, 2027.
- 2026-12-26: Project Toolkit Overhaul: every active tool (`T01`–`T78`) has a Markdown ICM-actuator guide (`docs/tools/<stem>.md`), `registry.py guide`, MCP `toolkit_guide`, and `icm-actuator` cartridge (`tk_<stem>.json`). Multi-AI routing and `icm-actuator` are both strictly optional (`--single-ai` + `## Direct Run` fallback).
- 2026-12-26: 4-level ICM Tree-Map (`AGENTS.md` -> `icm/INDEX.md` -> `icm/areas/*.md` -> `docs/tools/*.md`) + Hot-Seat Orchestrator (`usage_radar.py`, `orchestrator.py`, `ai-dispatch chair|run|handoff`) with live `agy`/`codex` quota tracking and `<350`-token chair handoffs.

## Open Work
- Before starting work: check this repo's open PRs and unmerged branches (`gh pr list`, `git fetch --prune && git branch -a --no-merged <base>`). Review, finish, merge (with Stephen's OK) or close stale ones before opening new work. Don't leave work on a branch nobody tracks.
- See `~/AI-TODO.md` and `icm/INDEX.md`.
