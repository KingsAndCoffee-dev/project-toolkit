# ☕ The Big Brew: `dsm-hub` branch

![Scoreboard](docs/hub/scoreboard.svg)

This branch puts the whole setup in one place: the **Project Toolkit** (this repo), **DSM** (the orchestrator), the **ICM Actuator**, the local model bridge, the second-PC scripts and the **Orca** link.

![Before and after](docs/hub/before-after.svg)

## ✨ Lodestar: from idea to finished project
**[How it all works, with pictures and every feature](docs/hub/HOW-LODESTAR-WORKS.md)**

![Lodestar Home, with made-up projects](docs/hub/screens/home.jpg)

![From idea to finished](docs/hub/lodestar-journey.svg)

## 🗺️ How a request travels

```mermaid
flowchart LR
  A([🧑 You ask in Claude Code]) --> H{🪝 Hooks}
  H -->|simple chore| S[⚙️ ICM Actuator<br/>free]
  H -->|have a tool?| T[🧰 Toolkit shelf<br/>free]
  H -->|needs words| D[🎛️ DSM router]
  D --> L[🏠 Local model<br/>PC 1 or PC 2]
  D --> R[🔎 Research]
  D --> Q{{✋ Waits for your Approve}}
  Q --> P[💳 Paid model]
  Q --> O[🐋 Orca agent screens]
  S & T & L & R & P & O --> C([✅ Chat checks the result])
```

![Cost ladder](docs/hub/ladder.svg)

## 📦 What is where

| Folder | What it is |
| --- | --- |
| `tools/`, `docs/tools/` | The toolkit, now 98 tools with a guide each |
| `starter-shelf/` | Reusable skills, including five new ones |
| `hub/dsm/` | DSM: queue, router, approvals, dashboard, wizard, Orca screens |
| `hub/icm-actuator/` | ICM Actuator: local chores with a safety gate (keeps its own licence) |
| `hub/local-ai/` | Local model bridge and setup |
| `hub/dual-pc/` | Second-PC connection and dashboard scripts (change names and addresses; bring your own keys) |
| `hub/orca/` | Orca install script |
| `hub/claude-setup/` | Example `CLAUDE.md` rules and the two chat hooks |

![Timeline](docs/hub/timeline.svg)

# 📜 Changelog: `dsm-hub` compared with `main`

About 250 files changed and 23,500 lines added.

## 🎛️ DSM, the orchestrator (new: not on `main`)

**Queue and routing**
- A job queue with claims, leases and recovery after a restart.
- A cheapest-first router over 10 capabilities; unclear jobs are sorted by a local model.
- A worker on the second PC, so both computers draft at once.
- Paid models are asked only when research finds too little, each job waits for a person's approval, and approvals expire.

**Free local help**
- `coder:` and `bigcoder:` local coding models.
- `draft:` retries local models until your tests pass.
- `look:` asks a local vision model about a screenshot.
- Batch jobs, idle-PC drafts and a Keep/Discard tally.
- Third helper: Antigravity.

**The dashboard**
- One page with tabs for jobs, both PCs, the toolkit, usage, chat and a project map.
- A scoreboard of measured jobs per model, plus a weekly chat usage line.
- Windows notifications and phone pings when a job is waiting.
- A night report that runs a hand-edited list of read-only jobs.
- **Start new project** wizard: setup steps, a planning chat, a build chat and a review.
- **Orca screens** tab and the `orca:` hand-off (approval needed).

**Keeping chats cheap**
- A usage check after each reply, and lessons learned from repeated waste.
- A long chat is told once to write its notes and suggest a new one.
- Big-task flow: batched searches, results, one approval button.

## 🧰 Toolkit (compared with `main`)

**18 new tools**

| IDs | Tools |
| --- | --- |
| T99–T101 | Screenshot, Edge Cleaner, Image Batch |
| T102–T103, T86–T89 | Toolbox, Worklog Line, Chat Search, Queue Reader, Other PC, Contact Sheet |
| T90–T93 | Sheet Slicer, Art Blanker, Log Finder, Draft Sniffer |
| T94–T98 | Outgoing Filter, Polite Fetch, Find Catalogue, Tool First, Context File |

**Changed**
- `orchestrate` tool added to the MCP server: hand work to DSM from any chat. It cannot approve anything.
- Tool First hook matches tools to each request before a model does the work.
- Tool suggestions match whole words, so "off" no longer matches "offline".
- Screenshot can find cut-off or covered layout; new design picker and fit check.
- Five starter skills: handoff, grilling, gate-integrity, second-look, silent-failures.
- Research reaches GitHub on Windows and says when a source fails; the pre-commit hook works with the Windows Store Python stub.

**Heads-up: tool numbers.** `main` and the local copy had both used T76–T80. `main` keeps those numbers; the local five are now T94–T98.

## ⚙️ ICM Actuator (new: not on `main`)
- A warm local nano model that routes plain English to safe tools; changing actions are blocked.
- A bounded In → Do → Out → Check loop with its own command line.
- Runs on Windows, macOS and Linux with pinned llama.cpp builds.
- Two batches of improvements (22 High+Quick, then 8 High-impact).
- Toolkit actions, an activity log and many plain-English fixes.
- Windows fixes, including a secret-path hole.

## 🔌 Local models and Orca
- Local model bridge with a GPU fix and sign-in autostart.
- Orca install script, DSM screens and tests.

## 🚫 Left out on purpose
Anything not needed to get the tools running: private apps and client work, notes, plans and saved chats, logs, keys and tokens, personal machine setup scripts, artwork and design files. Personal names and user paths were replaced, apart from licence notices.

## ✅ What was checked
- Toolkit checks: tree, budget, network, design and tests pass. The instruction check is waiting for a person to review the changed rule files and accept them.
- DSM: 301 tests pass in the working copy; in this folder layout 268 pass and 33 expect files that live outside it. ICM Actuator: 74 tests run, 4 skipped.
- Not tried: a fresh install on a clean computer, or macOS and Linux for the new DSM parts.

## 🧪 Running the parts
DSM expects this layout in one workspace folder:

```text
workspace/
  orchestrator/     <- hub/dsm
  icm-actuator/     <- hub/icm-actuator
  project-toolkit/  <- this repo
  .claude/hooks/    <- hub/claude-setup/hooks
```

---

# THE ROYAL ROAST (AI Master ICM Toolkit)

> Fork of [KingsAndCoffee-dev/project-toolkit](https://github.com/KingsAndCoffee-dev/project-toolkit) (MIT). See `CHANGELOG.md` for what changed.

Small checks and blank Markdown templates for any project. Standard library only; nothing to install.

**New here? Read [START-HERE.md](START-HERE.md).** How it works: [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md). What to do over the life of a project so it stays effective: [docs/KEEP-IT-EFFECTIVE.md](docs/KEEP-IT-EFFECTIVE.md).

Copy this folder into your project as `toolkit/` and run the tools from the project root.

| Name | File | What it does |
| --- | --- | --- |
| **FIRST POUR** | `tools/first_pour.py` | Startup check: confirms the toolkit works on this computer |
| **LAST CALL** | `tools/gate.py` | Runs every check in `gate.json` (`--fast` for quick inner-loop checks, or pass step names) |
| **WIPE DOWN** | `tools/tree_check.py` | Finds conflict markers, whitespace damage, stray or secret-looking new files |
| **KINGSGUARD** | `tools/instruction_check.py` | Flags unreviewed or unsafe changes to agent instruction files |
| **NO REFILLS** | `tools/lint_ratchet.py` | Lets ESLint problem counts go down, never up |
| **SPILL CHECK** | `tools/secret_scan.mjs` | Looks for keys and secrets in a folder about to ship |
| **ROAST** | `tools/ui_check.py` | Finds AI-looking UI: pills, gradients, emoji icons, filler copy, one-off colors |
| **DESIGN SCAN** | `tools/design_scan.py` | Judges a project against its design profile (creates one if missing), records findings and suggests edits |
| **BARISTA** | `templates/barista/SHARED-CHAT.md` | One coordinator chat shared by the AIs you have: you name it, it learns with your OK, and a second AI checks risky work |
| **CALLED IT** | `tools/called_it.py` | Shared to-do list on GitHub Issues: collaborators and their agents claim, hand off and finish |
| **ROUND TABLE** | `tools/round_table.py`, `templates/ROUND-TABLE.md` | Says whether work may be pushed or is held for review |
| **HOUSE RULES** | `tools/house_rules.py` | Yes/no questions asking an admin what a new collaborator may do |
| **TOOLKIT** | `tools/toolkit.py`, `tools/toolkit_ui.py`, `Start-Toolkit.bat` / `.command` | The friendly front door: a menu and a point-and-click window that run the checks and explain results in plain words, with a ready-made message to paste to your AI |
| **AGENT HOOKS** | `tools/agent_hooks.py`, `templates/hooks/` | Enforces the rules: denies secret reads, force-pushes and pushes without a fresh passing gate; asks a person before instruction-file edits (Claude Code PreToolUse hook) |
| **HOUSE BLEND** | `tools/house_blend.py` | One `AI-RULES.md` generates `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`; `--check` catches drift |
| **INIT** | `tools/init.py` | Detects your project, writes `gate.json`, records the KINGSGUARD baseline after you confirm, installs a pre-commit hook (`--hooks`), copies a profile (`--install`) |
| **ROAST RENDER** | `tools/ui_render.cjs` | Checks the drawn page: contrast, tap size, overflow, focus rings, screenshots (needs Playwright) |
| **EQUAL ACCESS** | `tools/equal_access.py` | WCAG 2.2 scan in a browser (needs the accessibility-checker CLI) |
| **RENDERLINT** | `tools/renderlint.py` | Drawn contrast, overflow, overlap, small text (needs the renderlint CLI) |
| **LIGHTHOUSE CI** | `tools/lighthouse_ci.py` | Lab scores for performance, a11y, best practices, SEO (needs `@lhci/cli`) |
| **LINKINATOR** | `tools/linkinator_check.py` | Crawls live http(s) links (needs the linkinator CLI) |
| **OPENSEO** | `tools/openseo_check.py` | Title, canonical, social tags, structured data (needs the OpenSEO CLI; no PageSpeed key) |
| **REVIEW TRIGGER** | `tools/review_trigger.py` | A script decides when a second AI must review, and measures whether reviews ever find anything |
| **NETWORK AUDIT** | `tools/network_audit.py` | Fails if a tool reaches the network without being declared in `tools/network_allow.json` |
| **LATTE ART** | `site-kit/` | Site mockup kit: live 3D models with picture fallbacks, auto-finish scroll, lead-first form, Wix hand-off (needs `npm install` in `site-kit/live3d`) |
| **BOX MAP** | `tools/box_map.cjs` | Lists every visible rectangle on a screen, flags a box inside a box, takes a picture (needs Chrome) |
| **BUTTON MAP** | `tools/button_map.cjs` | Read-only Electron site audit: checks every link/button for broken URLs, size under 44px, off-screen or overlaps (needs Electron) |
| **FOLDER MAP** | `tools/folder_map_sync.py` | Auto-syncs an ICM projects table (git status + stage pass counts) in a Markdown folder map |
| **SAFE PUSH** | `tools/safe_push.py` | Runs `gate.py`, shows unpushed commits, requires typed `yes`, then pushes the current branch (never force-pushes) |
| **MERGE CHECK** | `tools/merge_check.py` | Test-merges your branch onto a target branch, runs `gate.py`, and logs the result without pushing |
| **THE COURT** | `tools/rules_court.py` | Harvests local AI rules and lets AIs vote skeptically. Advisory: a person adds rules with `--approve S1,S2` (backed up first); `--max-reviewers` caps cost |
| **TODO BATCH** | `tools/todo_batch.py` | Runs a JSON batch of local tasks idempotently and removes matching lines from a TODO file only after they pass |
| **GEMINI CLI** | `tools/gemini_cli.py` | Cross-platform Gemini helper (`setup`, `ask`, `research`, `image`) with OS secret storage, privacy guard and typed-`yes` image guard |
| **LOG SEARCH** | `tools/log_search.py` | Finds one line in work logs, reports and DSM job results (SQLite FTS5) |
| **CODE CHECK** | `tools/code_check.py` | Flags risky lines in model-drafted files or diffs; rules in `tools/code_rules.json` |
|  | `docs/UI-RULES.md` | Interface rules for removing that slop |
|  | `templates/AGENTS.md` | A starter rules file for AI agents: short replies, scope, verification |
|  | `templates/workflow/` | A staged workflow for an agent or a person |
|  | `templates/map/` | Cards that describe a code base |

Python 3.9+ and git. Everything else is optional (Node, gh, Electron, Playwright, the AI CLIs); `first_pour.py` reports each as found or "optional, missing". Works on Windows, macOS and Linux. Nothing here grants permissions or changes settings. The tools that can reach a network are declared in `tools/network_allow.json`
and checked by NETWORK AUDIT: CALLED IT and HOUSE RULES (GitHub via `gh`), GEMINI CLI (Google API), THE COURT (your local `claude`/`agy` CLIs),
SAFE PUSH (your git remote, after a typed `yes`), BUTTON MAP and ROAST RENDER (the page you point them at).
`lint_ratchet.py` runs only the ESLint your project already has. Read a script before you run it.

**Layers.** Core (checks, gate, push control, hooks): `init.py --install DEST --profile core`. Agents (rules, coordination, to-do): `--profile agents`.
Site kit (3D, forms, Wix add-on): `--profile site`. `all` is the default.

## Planned (not built into this repo yet)

| Name | What it will do |
| --- | --- |
| **ONE SHOT** | Turns a multi-step job into one script |

**Start here:** after copying the folder, run `python3 toolkit/tools/init.py --hooks` to set up your project, or just run `python3 toolkit/tools/first_pour.py` (Windows: `py toolkit\tools\first_pour.py`).
It checks what's installed and tests the tools in throwaway folders.

## License

MIT. See `LICENSE`.
