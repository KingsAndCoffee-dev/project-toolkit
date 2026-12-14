# START HERE

**The Royal Roast:** small checks and blank templates for any project. They install nothing and use no AI.
Only the shared to-do list and house rules go online.

## 3 steps

1. Copy this folder into your project as `toolkit/`.
2. From your project folder, run `python3 toolkit/tools/first_pour.py` (Windows: `py toolkit\tools\first_pour.py`).
3. See `Status: pass`? You're ready.

Needs Python 3.9+, git and Node.

## What do you want to do?

Commands run from your project folder. On Windows use `py` for `python3`.

| I want to | Run or open |
| --- | --- |
| Run all my checks | `python3 toolkit/tools/gate.py` (first copy `toolkit/gate.example.json` to `gate.json` and edit it) |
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

## Good to know

- `instruction_check.py` fails the first time. Read your instruction files, then run it with `--update-baseline`.
- Read a script before you run it.
- More detail: `README.md`.
