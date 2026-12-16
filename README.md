<div align="center">

# THE ROYAL ROAST
**AI Master ICM Toolkit**

Small checks and blank Markdown templates for any project. Standard library only; nothing to install.

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-555555?style=flat-square)
![Dependencies](https://img.shields.io/badge/Dependencies-Stdlib%20Only-2EA44F?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-blue?style=flat-square)

**New here? Read [START-HERE.md](START-HERE.md).**

</div>

---

## Quick Start

Copy this folder into your project as `toolkit/`, then run the startup check from your project root:

```bash
# macOS / Linux
python3 toolkit/tools/first_pour.py

# Windows
py toolkit\tools\first_pour.py
```

It checks what's installed and tests the tools in throwaway folders.

---

## What's Inside

<details open>
<summary><strong>Checks & Gates</strong> — Startup, inner-loop, lint, secrets, and safe push</summary>

| Name | File | What it does |
| --- | --- | --- |
| **FIRST POUR** | `tools/first_pour.py` | Startup check: confirms the toolkit works on this computer |
| **LAST CALL** | `tools/gate.py` | Runs every check in `gate.json` (`--fast` for quick inner-loop checks, or pass step names) |
| **WIPE DOWN** | `tools/tree_check.py` | Finds conflict markers, whitespace damage, stray or secret-looking new files |
| **KINGSGUARD** | `tools/instruction_check.py` | Flags unreviewed or unsafe changes to agent instruction files |
| **NO REFILLS** | `tools/lint_ratchet.py` | Lets ESLint problem counts go down, never up |
| **SPILL CHECK** | `tools/secret_scan.mjs` | Looks for keys and secrets in a folder about to ship |
| **MERGE CHECK** | `tools/merge_check.py` | Test-merges your branch onto a target branch, runs `gate.py`, and logs the result without pushing |
| **SAFE PUSH** | `tools/safe_push.py` | Runs `gate.py`, shows unpushed commits, requires typed `yes`, then pushes the current branch (never force-pushes) |

</details>

<details>
<summary><strong>AI, Rules & Workflows</strong> — Shared chat, rules vetting, task batches, and Gemini CLI</summary>

| Name | File | What it does |
| --- | --- | --- |
| **BARISTA** | `templates/barista/SHARED-CHAT.md` | One coordinator chat shared by the AIs you have: you name it, it learns with your OK, and a second AI checks risky work |
| **CALLED IT** | `tools/called_it.py` | Shared to-do list on GitHub Issues: collaborators and their agents claim, hand off and finish |
| **ROUND TABLE** | `tools/round_table.py`, `templates/ROUND-TABLE.md` | Says whether work may be pushed or is held for review |
| **HOUSE RULES** | `tools/house_rules.py` | Yes/no questions asking an admin what a new collaborator may do |
| **THE COURT** | `tools/rules_court.py` | Harvests local AI rules, lets multiple AIs vote skeptically, crowns only unanimous rules with automatic backups |
| **TODO BATCH** | `tools/todo_batch.py` | Runs a JSON batch of local tasks idempotently and removes matching lines from a TODO file only after they pass |
| **FOLDER MAP** | `tools/folder_map_sync.py` | Auto-syncs an ICM projects table (git status + stage pass counts) in a Markdown folder map |
| **GEMINI CLI** | `tools/gemini_cli.py` | Cross-platform Gemini helper (`setup`, `ask`, `research`, `image`) with OS secret storage, privacy guard and typed-`yes` image guard |

</details>

<details>
<summary><strong>Site & UI</strong> — Design checks, 3D mockup kit, and link/button audits</summary>

| Name | File | What it does |
| --- | --- | --- |
| **ROAST** | `tools/ui_check.py` | Finds AI-looking UI: pills, gradients, emoji icons, filler copy, one-off colors |
| **DESIGN SCAN** | `tools/design_scan.py` | Judges a project against its design profile (creates one if missing), records findings and suggests edits |
| **LATTE ART** | `site-kit/` | Site mockup kit: live 3D models with picture fallbacks, auto-finish scroll, lead-first form, Wix hand-off (needs `npm install` in `site-kit/live3d`) |
| **BUTTON MAP** | `tools/button_map.cjs` | Read-only Electron site audit: checks every link/button for broken URLs, size under 44px, off-screen or overlaps (needs Electron) |
| **UI RULES** | `docs/UI-RULES.md` | Interface rules for removing that slop |

</details>

<details>
<summary><strong>Templates</strong> — Starter files for agents, workflows, and codebase maps</summary>

| File | What it does |
| --- | --- |
| `templates/AGENTS.md` | A starter rules file for AI agents: short replies, scope, verification |
| `templates/workflow/` | A staged workflow for an agent or a person |
| `templates/map/` | Cards that describe a code base |

</details>

---

## Requirements & Safety

Python 3.9+ and git; Node for the secret scan. Works on Windows, macOS and Linux. Nothing here grants permissions or changes settings, and only CALLED IT, HOUSE RULES, THE COURT (when invoking AI CLIs) and GEMINI CLI contact a server (`lint_ratchet.py` runs only the ESLint your project already has). Read a script before you run it.

## Planned (not built into this repo yet)

| Name | What it will do |
| --- | --- |
| **ONE SHOT** | Turns a multi-step job into one script |
| **HOUSE BLEND** | Points every AI at one shared rules file |

## License

MIT. See [LICENSE](LICENSE).
