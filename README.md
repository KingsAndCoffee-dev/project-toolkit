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
| **AXE CORE** | `tools/axe_core.py` | WCAG scan in a browser (needs `@axe-core/cli` and a matching ChromeDriver) |
| **PA11Y** | `tools/pa11y_check.py` | Accessibility scan with the htmlcs runner (needs the pa11y CLI) |
| **HTML VALIDATE** | `tools/html_validate.py` | Lint HTML files (needs the html-validate CLI) |
| **MARKUPLINT** | `tools/markuplint_check.py` | Lint HTML names, ARIA, and permitted content (needs the markuplint CLI) |
| **BACKSTOPJS** | `tools/backstop_check.py` | Compare page screenshots to a saved reference (needs the BackstopJS CLI) |
| **REVIEW TRIGGER** | `tools/review_trigger.py` | A script decides when a second AI must review, and measures whether reviews ever find anything |
| **NETWORK AUDIT** | `tools/network_audit.py` | Fails if a tool reaches the network without being declared in `tools/network_allow.json` |
| **LATTE ART** | `site-kit/` | Site mockup kit: live 3D models with picture fallbacks, auto-finish scroll, lead-first form, Wix hand-off (needs `npm install` in `site-kit/live3d`) |
| **BUTTON MAP** | `tools/button_map.cjs` | Read-only Electron site audit: checks every link/button for broken URLs, size under 44px, off-screen or overlaps (needs Electron) |
| **FOLDER MAP** | `tools/folder_map_sync.py` | Auto-syncs an ICM projects table (git status + stage pass counts) in a Markdown folder map |
| **SAFE PUSH** | `tools/safe_push.py` | Runs `gate.py`, shows unpushed commits, requires typed `yes`, then pushes the current branch (never force-pushes) |
| **MERGE CHECK** | `tools/merge_check.py` | Test-merges your branch onto a target branch, runs `gate.py`, and logs the result without pushing |
| **THE COURT** | `tools/rules_court.py` | Harvests local AI rules and lets AIs vote skeptically. Advisory: a person adds rules with `--approve S1,S2` (backed up first); `--max-reviewers` caps cost |
| **TODO BATCH** | `tools/todo_batch.py` | Runs a JSON batch of local tasks idempotently and removes matching lines from a TODO file only after they pass |
| **GEMINI CLI** | `tools/gemini_cli.py` | Cross-platform Gemini helper (`setup`, `ask`, `research`, `image`) with OS secret storage, privacy guard and typed-`yes` image guard |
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
