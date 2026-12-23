# START HERE

**The Royal Roast:** small checks and blank templates for any project. They install nothing and use no AI.
Only the shared to-do list and house rules go online.

## Easiest way (no terminal)

1. Install Python from python.org (free, once).
2. Copy this folder into your project as `toolkit/`.
3. Double-click **Start-Toolkit.bat** (Windows) or **Start-Toolkit.command** (Mac). Linux: run `./start-toolkit.sh`.
4. A page opens in your browser. Press **Set up my project**, then **Check my work**. It explains everything in plain words and can write a message for your AI when something is wrong.

Prefer typing? `python3 toolkit/tools/toolkit.py` shows the same four choices as a menu.

## 3 steps (the developer way)

1. Copy this folder into your project as `toolkit/`.
2. From your project folder, run `python3 toolkit/tools/first_pour.py` (Windows: `py toolkit\tools\first_pour.py`).
3. See `Status: pass`? You're ready.

Needs Python 3.9+ and git. Node, gh and the rest are optional; `first_pour.py` tells you which.

## What do you want to do?

Commands run from your project folder. On Windows use `py` for `python3`.

| I want to | Run or open |
| --- | --- |
| Set everything up for my project | `python3 toolkit/tools/init.py --hooks` (detects your stack, writes `gate.json`) |
| Make my AI rules enforced, not just requested | Merge `toolkit/templates/hooks/claude-settings.example.json` into `.claude/settings.json` |
| Keep every AI on one rules file | `python3 toolkit/tools/house_blend.py --write` (from `AI-RULES.md`) |
| Check the page a browser draws (contrast, tap size, focus) | `node toolkit/tools/ui_render.cjs index.html --shots shots` (needs Playwright) |
| Scan WCAG 2.2 in a browser | `python3 toolkit/tools/equal_access.py http://127.0.0.1:8000/` (needs `achecker`) |
| Check drawn contrast and overflow | `python3 toolkit/tools/renderlint.py http://127.0.0.1:8000/` (needs `renderlint`) |
| Lab performance and SEO scores | `python3 toolkit/tools/lighthouse_ci.py http://127.0.0.1:8000/` (needs `lhci`) |
| Crawl live page links | `python3 toolkit/tools/linkinator_check.py http://127.0.0.1:8000/` (needs `linkinator`) |
| Check title, social tags, JSON-LD | `python3 toolkit/tools/openseo_check.py http://127.0.0.1:8000/` (needs `openseo`) |
| Scan a page with axe-core | `python3 toolkit/tools/axe_core.py http://127.0.0.1:8000/` (needs `axe`) |
| Scan a page with Pa11y htmlcs | `python3 toolkit/tools/pa11y_check.py http://127.0.0.1:8000/` (needs `pa11y`) |
| Lint HTML files | `python3 toolkit/tools/html_validate.py index.html` (needs `html-validate`) |
| Lint HTML names and ARIA | `python3 toolkit/tools/markuplint_check.py index.html` (needs `markuplint`) |
| Compare page screenshots | `python3 toolkit/tools/backstop_check.py test --config backstop.json` (needs `backstop`) |
| Know when a second AI must review | `python3 toolkit/tools/review_trigger.py check --base origin/main` |
| Run all my checks | `python3 toolkit/tools/gate.py` (`--fast` for quick checks; start from `toolkit/gate.example.json`) |
| Check before a commit | `python3 toolkit/tools/tree_check.py` |
| Check AI instruction files | `python3 toolkit/tools/instruction_check.py` |
| Stop lint getting worse | `python3 toolkit/tools/lint_ratchet.py` (needs ESLint) |
| Find secrets before shipping | `node toolkit/tools/secret_scan.mjs dist` |
| Find AI-looking UI | `python3 toolkit/tools/ui_check.py src` |
| Share a to-do list with collaborators | `python3 toolkit/tools/called_it.py list` (also `add`, `claim`, `handoff`, `done`; needs `gh`) |
| Know if I may push | `python3 toolkit/tools/round_table.py` (rules: copy `toolkit/templates/ROUND-TABLE.md` to your project) |
| Set what a new collaborator may do | `python3 toolkit/tools/house_rules.py ask USERNAME` |
| Share one chat across AIs | `toolkit/templates/barista/SHARED-CHAT.md` |
| Give an AI its rules | `toolkit/templates/AGENTS.md` |
| Build a site mockup (3D, scroll, lead form, Wix) | `toolkit/site-kit/README.md` |
| Audit a website's buttons & links | `electron toolkit/tools/button_map.cjs out https://example.com` |
| Sync an ICM folder map | `python3 toolkit/tools/folder_map_sync.py --map FOLDER-MAP.md --root ./projects --write` |
| Push only after checks + typed yes | `python3 toolkit/tools/safe_push.py` |
| Test-merge a branch before pushing | `python3 toolkit/tools/merge_check.py --base main` |
| Multi-AI vote on shared AI rules | `python3 toolkit/tools/rules_court.py --rules AI-RULES.md --list` |
| Run a local TODO task batch | `python3 toolkit/tools/todo_batch.py tasks.json --todo TODO.md` |
| Ask/research/generate via Gemini | `python3 toolkit/tools/gemini_cli.py setup` (then `ask`, `research`, `image`) |

## Keep it working

Protection fades if nobody looks at it. Once a week, press **Run a health check** in the window (or `python3 toolkit/tools/toolkit.py health`). The full routine is in `docs/KEEP-IT-EFFECTIVE.md`, and how everything works is in `docs/HOW-IT-WORKS.md`.

## Good to know

- `instruction_check.py` fails the first time. Read your instruction files, then run it with `--update-baseline`.
- Read a script before you run it.
- More detail: `README.md`.
