# Project toolkit

Small checks and blank Markdown templates for any project. Standard library only; nothing to install.

Copy this folder into your project as `toolkit/` and run the tools from the project root.

| File | What it does |
| --- | --- |
| `tools/gate.py` | Runs every check in `gate.json` (start from `gate.example.json`) |
| `tools/tree_check.py` | Finds conflict markers, whitespace damage, stray or secret-looking new files |
| `tools/instruction_check.py` | Flags unreviewed or unsafe changes to agent instruction files |
| `tools/lint_ratchet.py` | Lets ESLint problem counts go down, never up |
| `tools/secret_scan.mjs` | Looks for keys and secrets in a folder about to ship |
| `tools/ui_check.py` | Finds AI-looking UI: pills, gradients, emoji icons, filler copy, one-off colors |
| `docs/UI-RULES.md` | Interface rules for removing that slop |
| `templates/AGENTS.md` | A starter rules file for AI agents: short replies, scope, verification |
| `templates/workflow/` | A staged workflow for an agent or a person |
| `templates/map/` | Cards that describe a code base |

Python 3.9+ and git; Node for the secret scan. Nothing here grants permissions, changes settings or contacts a server
(`lint_ratchet.py` runs only the ESLint your project already has). Read a script before you run it.

## License

MIT. See `LICENSE`.
