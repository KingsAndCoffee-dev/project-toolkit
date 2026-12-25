# Multi-AI Local + GitHub Workflow

One shared control plane across **Local (0 tokens)**, **Gemini**, **Claude**, and **ChatGPT/Codex** subscriptions.

## 1. The 4-Tier Routing Table (`ai-dispatch`)

| Tier | Engine | Cost / Quota | Use For | Avoid / Guardrail |
|---|---|---|---|---|
| **Tier 0** | `icm-actuator` (`:9931`) + Royal Roast | \$0, 0 cloud tokens | `git status`, `gate.py`, `graphify`, `ruff`, `secret_scan`, `workflow-doctor` | Never pass `--approve` without Stephen's OK |
| **Tier 1** | **Gemini** (Antigravity / `gemini` CLI) | Gemini subscription / free tier | Wide-context exploration, video/YouTube (`gemini-watch`), UI/design, web research, planning | **No money, mail, customer, or benefits data on free API** (`--sensitive` blocks it) |
| **Tier 2** | **Claude** (`claude` CLI) | Claude subscription | Multi-file refactors, deep debugging, Rust/Tauri/FastAPI, hook-guarded edits | **Never use an Anthropic API key** |
| **Tier 3** | **ChatGPT / Codex** (`codex` CLI) | ChatGPT subscription | Scoped features/tests, cross-AI review, image batches (check `~/bin/codex-usage`, stop at 70%) | `codex-azure` is burst overflow only until Jan 5, 2027 |

## 2. Daily Flow (Local -> GitHub)

1. **Preflight (0 tokens):** Run `~/bin/workflow-doctor` (or `~/bin/icm-actuator run "<task>"`).
2. **Route:** Run `~/bin/ai-dispatch --task "<what you need>"` to pick the cheapest capable tier.
3. **Map before reading:** Query `graphify-out/graph.json` (`~/bin/graphify-all --hook` if stale).
4. **Handoff (<300 tokens):** When switching AIs, generate `_shared/handoff.md`:
   ```bash
   python3 ~/Developer/project-toolkit/tools/handoff_note.py \
     --root . --from gemini --to claude --next "Implement fix" --compact --out _shared/handoff.md
   ```
5. **Cross-Model Review:** Before merging non-trivial work, run `~/bin/ai-dispatch --review --author <ai>` — the reviewer must differ from the author.
6. **Design Folder Evolution:** Any UI or visual change must update `~/Developer/design/profiles/<project>/PROFILE.md` alongside the code.
7. **Sarge Grok Bot (Bash / Commit / Push Executor):** Coding AIs prepare one verified bash/commit/push block and hand it to **Sarge Grok Bot** (never auto-pushing without Stephen's OK).
8. **Gate & Push (`safe_push.py` + `round_table.py`):**
   - Run `python3 ~/Developer/project-toolkit/tools/safe_push.py`.
   - `ROUND-TABLE.md` allows direct push to `main` for small, safe diffs (`<=10` files, `<=300` lines, no protected files).
   - Larger or protected changes return `HOLD` and prompt for a branch + PR (`gh pr create --fill`).
7. **GitHub CI & Shared Work:**
   - Repos call `KingsAndCoffee-dev/project-toolkit/.github/workflows/reusable-gate.yml@main` (`toolkit-gate.yml`).
   - Shared multi-person/multi-AI tasks use `python3 ~/Developer/project-toolkit/tools/called_it.py` (GitHub Issues).
