# Multi-AI Local + GitHub Workflow

One shared control plane across **Local (0 tokens)**, **Gemini**, **Claude**, **ChatGPT/Codex**, and **Grok** subscriptions.

## Job relay

Start in the target repository. Use a trusted local test command.

```bash
job=$(ai-dispatch relay new --task "Fix parser" --done "Reject malformed input" \
  --test "python3 -m unittest")
ai-dispatch relay next "$job" --dry-run
ai-dispatch relay next "$job"
ai-dispatch relay status "$job" --json
ai-dispatch relay status
ai-dispatch scoreboard
```

Each `next` runs one stage. Resume using the folder name or path.
The script passes only `job.md` and the previous stage output.

The working AI decides where mid-work comments belong. Stop or cancel immediately.
Ask Stephen before changing an approved plan or adding costly scope.

- Related: `ai-dispatch relay note "$job" "Reject blank input too"` appends to
  `job.md` for the next worker. Failed and waiting jobs stay stopped.
- Unrelated: `ai-dispatch relay note --new "Check the help text"` creates a
  separate job and handoff. Tell Stephen in one line. Optional flags include
  `--done`, `--test` and `--ui`. By default, Stephen confirms the result
  and the gate runs only `gate.py`.

Both forms accept `--json` and refuse sensitive text or suspected credentials.

| Stage | Worker | Result |
|---|---|---|
| Plan | Claude, then Codex | Read-only plan |
| Build | Codex or less-loaded Claude | Workspace edits and summary |
| Review | Other builder, with agy available for reserve relief | Pass or return to build |
| QA | agy for `--ui` | Visual check or recorded skip |
| Gate | Local | Test command, then toolkit gate |

Two review failures allow two rebuilds. A third failure stops the job.
Missing verdicts and failed commands stop immediately.
Without an eligible builder, retry later. Review is skipped when all reviewers are at reserve, or when no independent reviewer is installed.
The gate runs the supplied shell command from the original working directory.
Inspect job folders before resuming. Never run an untrusted job.
Success leaves the job waiting for Stephen. Publishing requires separate approval.

Use `--sensitive` to exclude Google workers and hide task labels.
Use `--risk high` for difficult work. High effort requires both meters below 50%.
agy uses the highest reading across pools for each quota window.
Ordinary coding stays on Claude and Codex.
An explicit `--ai agy` coding request requires `AI_DISPATCH_ALLOW_AGY_CODING=1`.
Privacy and quota checks still apply.

Jobs live under `~/ai-jobs`. Keep this directory outside synced storage.
Outcomes go to `~/Library/Logs/ai-dispatch/outcomes.jsonl`.
Tests can override `AI_JOBS_DIR` and `AI_DISPATCH_OUTCOME_DIR`.
The scoreboard counts executed stages and completed runs, excluding skips.
Test and review rates exclude missing results. JSON rates range from zero to one.

```bash
ai-dispatch scoreboard --record '{"worker":"local","stage":"gate","exit_ok":true,"tests":"pass"}' --json
```

## 0. Single-AI & Local-Only Mode (Multi-AI Optional)

Multiple AIs and `icm-actuator` are **optional**. If you only use one AI (or run tools directly in a terminal):
- Route with `python3 tools/ai_router.py --single-ai gemini --task "<task>"` (or `--available local,gemini`, or set `AI_SINGLE_ENGINE=gemini`).
- Run any tool directly using the `## Direct Run` command in its `docs/tools/<tool>.md` guide (or `python3 tools/registry.py guide <ID>`).
- Replace cross-model review with `python3 tools/gate.py` + `python3 tools/tool_guides.py check`.

## 1. The 4-Tier Routing Table (`ai-dispatch`)

| Tier | Engine | Cost / Quota | Use For | Avoid / Guardrail |
|---|---|---|---|---|
| **Tier 0** | `icm-actuator` (`:9931`) + Royal Roast | \$0, 0 cloud tokens | `git status`, `gate.py`, `graphify`, `ruff`, `secret_scan`, `workflow-doctor` | Never pass `--approve` without Stephen's OK |
| **Tier 1** | **Gemini** (Antigravity CLI) | Google AI Pro shared quota | Automation, 200K+ context, browser or multimodal checks, public research | **No money, mail, customer, or benefits data on free API** (`--sensitive` blocks it) |
| **Tier 2** | **Claude** (`claude` CLI) | Claude subscription | Multi-file refactors, deep debugging, Rust/Tauri/FastAPI, hook-guarded edits | **Never use an Anthropic API key** |
| **Tier 3** | **ChatGPT / Codex** (`codex` CLI) | ChatGPT subscription | Scoped features/tests, cross-AI review, image batches (check `~/bin/codex-usage`, stop at 70%) | No paid overflow |

### Headless by default

- Workers always run as CLIs with no window: `~/bin/ai-dispatch run --lane <name> --ai <ai> -- "<task>"`.
- It calls `claude -p`, `codex exec`, `agy -p`, or `gemini -p`. Add `--readonly` for audits and reviews.
- Grok Build headless runs use `cursor-agent -p`; Grok Bot stays manual.
- Never open or drive the Claude, Codex/ChatGPT, Antigravity, or Gemini desktop apps to run a worker.
- Use a desktop app only when a person is working in it, or the job needs the screen and no CLI can do it.

## 2. Daily Flow (Local -> GitHub)

1. **Preflight (0 tokens):** Run `~/bin/workflow-doctor` (or `~/bin/icm-actuator run "<task>"`).
2. **Route:** Run `~/bin/ai-dispatch --task "<what you need>"` with a sanitized task. Follow the live worker over the static tier.

   Use one worker for ordinary tasks. Recheck between phases.
   Rank by task fit, tighter quota window and dispatches during the past hour.
   Reserve workers at 70% five-hour or 85% weekly usage.
   Unmetered workers start halfway through the routing budget.
   Gemini public research uses Antigravity with `--role research --readonly`.
   Grok Build runs headless via `cursor-agent -p`. Check quota before handing off.
   Retry read-only jobs twice at most. Inspect writes before retrying.
   Only dispatched jobs count toward local load. Verify outputs with project tests.
3. **Map before reading:** Query `graphify-out/graph.json` (`~/bin/graphify-all --hook` if stale).
4. **Handoff (<300 tokens):** When switching AIs, generate `_shared/handoff.md`:
   ```bash
   python3 ~/Developer/project-toolkit/tools/handoff_note.py \
     --root . --from gemini --to claude --next "Implement fix" --compact --out _shared/handoff.md
   ```
5. **Cross-Model Review:** For complex or high-risk changes, run `~/bin/ai-dispatch --review --author <ai>` — the reviewer must differ from the author.
6. **Design Folder Evolution:** Any UI or visual change must update `~/Developer/design/profiles/<project>/PROFILE.md` alongside the code.
7. **Gate & Push (`safe_push.py` + `round_table.py`):**
   - Run `python3 ~/Developer/project-toolkit/tools/safe_push.py`.
   - `ROUND-TABLE.md` allows direct push to `main` for small, safe diffs (`<=10` files, `<=300` lines, no protected files).
   - **PR-Only Locked Repos:** Repos that require review hold all direct pushes (`- hold: *`); every change goes through a Pull Request approved by a maintainer.
   - Larger or protected changes return `HOLD` and prompt for a branch + PR (`gh pr create --fill`).
8. **GitHub CI & Shared Work:**
   - Repos call `KingsAndCoffee-dev/project-toolkit/.github/workflows/reusable-gate.yml@main` (`toolkit-gate.yml`).
   - Shared multi-person/multi-AI tasks use `python3 ~/Developer/project-toolkit/tools/called_it.py` (GitHub Issues).

## 3. Virtual C-Suite / Specialist Role Charter

| Role | Assigned Engine | Owns |
|---|---|---|
| **Principal Engineer** | Tier 2 Claude (general) / Tier 3 Codex (scoped) | Multi-file architecture, Rust/Tauri/Swift/TypeScript, tests |
| **AI/ML & Loop-Learning Lead** | Tier 1 Gemini + Tier 0 Local + Tier 3 Codex (**never Claude**) | GGUF, `mlx-lm` LoRA, Shepard, golden-set evals |
| **UI / Design Director** | Tier 2 Claude + `~/Developer/design/profiles/` | Visual polish, no-pills compliance, design profile updates |
| **CMO / Marketing Head** | Tier 1 Gemini + Tier 3 ChatGPT | Commercial storyboards, positioning, 12-month distribution |
| **QA & Security Warden** | Tier 0 Local (`gate.py`, `secret_scan`, `ui_check`) | Pre-commit gates, Cross-Model Review |
| **Public / X Monitoring** | **Grok Build (headless via `cursor-agent`)** | Public monitoring, background jobs, and X research (confirm quota first) |

## 4. Shepherd Protocol (Guided Autonomy & Unattended Safety — PC & Mac)

Shepherd scales smoothly from **New Users** (1 command, single AI, PC or Mac) to **Advanced Teams** (multi-AI, 2-layer Guided Autonomy, PR-only enforcement) with **zero extra paid services**.

### 4.1 Two-Layer Guided Autonomy Loop (PC & Mac)
1. **Layer 1 — Local Watcher (0 cloud tokens, \$0, every 30 min):**
   - Run once or install native OS scheduling on **macOS (`launchd`)** or **Windows (`Task Scheduler`)**:
     ```bash
     # New user (manual check, Mac or Windows PC):
     python3 tools/repo_audit.py --root ~/Developer

     # Guided Autonomy (installs 30-min launchd on Mac or Task Scheduler on PC):
     python3 tools/repo_audit.py --root ~/Developer --install-schedule --interval 30
     ```
   - Refreshes `FOLDER-MAP.md` safely, writes a pre-computed `NEXT-ACTIONS.md` queue (`~/.local/state/repo-audit/` on Mac/Linux, `%LOCALAPPDATA%\shepherd-repo-audit\` on Windows), and sends an OS notification **only when gaps change**.
2. **Layer 2 — Scheduled AI Triage (Low tokens, 1 reused thread):**
   - A lightweight scheduled automation (`flash_lite`, `--reuse-conversation`, e.g. every 4 hours during work hours) reads **only** `NEXT-ACTIONS.md` + `AI-TODO.md` + `gh pr list` — never re-scanning whole repos.
   - Replies `All clear` in 1 line when nothing changed, or outputs a ready-to-approve action brief when new gaps or PRs appear.

### 4.2 New User vs. Advanced User Matrix
| Level | Setup Time | What You Run | Safety Default |
|---|---|---|---|
| **New User (PC or Mac)** | 2 min | Single AI + `python3 tools/repo_audit.py` + `python3 tools/gate.py` | Manual review before every push |
| **Shared Team / Collaborator** | 5 min | Add `CONTEXT.md`, `.github/CODEOWNERS`, `PULL_REQUEST_TEMPLATE.md`, `reusable-hygiene.yml` | PR-only to `main`; GitHub Issues for shared tasks |
| **Advanced / Guided Autonomy** | 10 min | Layer 1 (`--install-schedule`) + Layer 2 scheduled triage + `orchestrator.py` | Fail-closed hooks; Draft PRs only; human OK to merge/push |

### 4.3 Hard Unattended Safety Rails
Unattended runs invoked via `orchestrator.py run` export `SHEPHERD_UNATTENDED=1` and obey hard safety rails:
- **Fail-closed hooks (`agent_hooks.py`):** Every `ASK` verdict converts to `DENY` so headless runs never hang. Reads/commands touching `.env`, `CREDENTIALS.txt`, or private keys are always `DENY`. Edits to `SHEPHERD.md` and other instruction/gate files require human approval (`DENY` unattended).
- **Branch-only isolation:** Unattended runs must never push to `main`/`master` or merge branches/PRs (`agent_hooks.py` denies `git push` to `main`/`master`, `git merge`, and `gh pr merge` when `SHEPHERD_UNATTENDED=1`). Scoped edits belong on an `auto/shepherd-*` branch and open a **Draft PR** only after `gate.py` and project tests pass.
- **Quota & fallback:** `orchestrator.py` checks `usage_radar.py` before dispatching, records 30m cooldowns on 429/rate-limit errors, and falls back to the next eligible worker when `--fallback` or `--ai auto` is active.
