# Changelog

**Lodestar lead chat (30 Dec 2026)**
- One chat per project: local questions, lead choice, Go, helpers through TEAM.md, permission cards, usage warnings, project preview, log and usage, open folder, new logo. Pictures and features: `docs/hub/HOW-LODESTAR-WORKS.md`.

**Hub branch (29 Dec 2026)**
- DSM, ICM Actuator, local models and Orca added under `hub/`; 18 tools merged in. Full list at the top of `README.md`.

## Unreleased

**Search, draft check and five skills (25 Dec 2026)**
- LOG SEARCH (`log_search.py`, T92), CODE CHECK (`code_check.py`, T93), and starter-shelf skills handoff, grilling, gate-integrity, second-look, silent-failures. `msi_run.py --help` no longer tries to connect.

**Glow, not boxes (Stephen, 25 Dec 2026)**
- New tool BOX MAP (`box_map.cjs`): lists every visible rectangle, flags a box inside a box, and takes a picture. Uses the Chrome already installed.
- New starters: `site-kit/patterns/glow-not-boxes.html` and `site-kit/template/compare-looks.html`.
- The rule and lessons are in the generic profile, UI rules, design lessons and testing notes.

**Agent hooks cover every shell tool**
- AGENT HOOKS now guards PowerShell and Monitor commands as well as Bash; before, both were allowed to read secret files and force-push.
- Windows spellings are caught: backslash paths, `git.exe`, PowerShell writes to rule files, `irm ... | iex`.
- Already have the hooks on? Run `python3 toolkit/tools/enable_hooks.py --write` again to update the matcher.

**Design toolkit additions (Stephen OK, 23 Dec 2026)**
- New wrappers, not installers: EQUAL ACCESS (`equal_access.py`, T71), RENDERLINT (`renderlint.py`, T72), LIGHTHOUSE CI (`lighthouse_ci.py`, T73), LINKINATOR (`linkinator_check.py`, T74), OPENSEO (`openseo_check.py`, T75).
- Each wrapper looks for a CLI already on the computer and exits if it is missing. slop-guard, stylelint, jest-image-snapshot, the fluid type calculator, and Tabler Icons were not added.
- `static-site` pack includes the five new checks.
- SAFE PUSH exits 1 when stdin is closed or hits end-of-file, including Windows `DEVNULL`. A missing terminal no longer looks like a quiet "not pushed".

**Guard fits newer Claude Code**
- AGENT HOOKS no longer asks about code in `.claude/worktrees/`, plan files or Claude's own memory. Rule and settings files there still ask.
- AGENT HOOKS now checks commands sent to the Claude app's Terminal panel. Run `enable_hooks.py --write` again to add it.

**Fixes from the toolkit audit**
- `--help` now prints help and exits on every tool. Before, `first_pour.py --help` ran the whole test suite, and a few others ran their checks.
- BUTTON MAP says it needs Electron instead of crashing when run with plain node.
- NANO ACTUATOR is declared in the network allowlist (local 127.0.0.1:9931 only).
- Tests no longer leave a todo_batch done record in the toolkit folder. A new test checks that every tool answers `--help`.
- PERM AUDIT passes as n/a on Windows, which has no POSIX permission bits.
- CI tests Python 3.9 on ubuntu-24.04; ubuntu-latest no longer ships it.
- BUTTON MAP no longer flags links inside a closed menu, or a fixed bottom bar over content that scrolls past it; link checks no longer stall on unread replies. Its test runs when Electron is found.
- The toolkit page's preferences window works again: `toolkit_ui.py` never imported `settings`. A new test covers it.

**Map and new tools**
- New: MAP ROOM (`graphify_all.py`, T69) refreshes every project's code map; FRAME GRAB (`video_frames.py`, T70) pulls a video's transcript and keyframes.
- SOCIAL CARD (`social_card.py`) is now registered (T68).
- TOKEN BUDGET adds `--skills DIR` (per-turn skill catalog cost, flags fat descriptions) and counts lines over 15 words.
- New `pre-commit` pack; `static-site` pack adds UI, link, a11y and asset checks; `icm-project` adds MAP ROOM.
- Fixed describers for CALLED IT (T21) and ROUND TABLE (T40).
- New `generic` design profile (`design_library.py brief generic`) and a brand-free starter page, `site-kit/template/index.html`, with four brand presets (`presets.html`).

## 0.14.0

**A start page that guides you**
- The window now opens on a start page: New project or Existing project, plus your recent projects ("Welcome back" with one-click Open).
- Each choice leads through a five-step guide: name it or pick the folder, set it up (including reading and approving AI rule files), switch on your AI tool, optionally add the starter skills, and a summary of what is in place with a button to open the dashboard.
- New project makes one new folder (name checked, never touches an existing folder) and starts tracking it. Recent projects live in your home folder only.
- "Switch project" in the side menu returns to the start page.

## 0.13.0

**A new look for the window**
- The window is rebuilt as a card dashboard (after the Scrolltide project roadmap screen): your folder and next step, your steps as tiles, the live progress as a roadmap with bars, and small cards for what waits for your OK, approved items, open wishes and a 7-day activity line. Every number is a real count from your own files; the savings figure is labelled an estimate.
- Soft gradients on the cards, three levels of shadow for depth, and the four points of light (key, fill, rim, ambient) on every button, with pressed, hover and disabled states from the crisp-lighting spec.
- Text stays at 14px or more, tap targets at 44px or more, reduced motion is respected, and the page still passes the toolkit's own design check (the gradients are marked as a deliberate exception).

## 0.12.1

- `ui_render.cjs` also flags a bordered or shadowed box inside another one (the design rules' "no card-in-card").
- App icon concepts and the recorded variant picks added to the design library.
- Checked the rest of the design bundle: the whitespace, conflict-marker and stray-file checks it suggested were already in `tree_check.py`; the remaining pieces are tied to a specific app, Electron or other runtimes and were left out.

## 0.12.0

**More design rules and parameters, from the design collaboration bundle**
- Example scroll-site added to the design library: the full plan (budget, motion rules, storyboard, content map), the 5-stage build plan, the three page mockups with their assets, and the button map data.
- `site_budget.py`: checks a built page against the plan's numbers (first screen, JavaScript, hero picture, pinned sections) plus outside scripts, fonts, reduced motion, video and WebGL.
- `ui_render.cjs` now also finds text under 14px, text cut off, controls off the screen, pill buttons and one word alone on a line (probes adapted from a site design scan).
- `activity.py stages` shows a build plan's stages as the live progress list.
- Already in the library from earlier imports (checked, not duplicated): the design-rules checker, the taste profile, the profiles and the crisp-lighting spec. Left out: the Electron scan runner, the React design bar, the Gemini helper scripts and the large videos.

## 0.11.0

**See the work, and check 3D models**
- `activity.py` and the window's **Live progress** panel: an AI's plan with phases ticking off, plus a live feed of what the toolkit did (offered items, wishes, searches, approvals). Also available to AIs as the `toolkit_progress` MCP tool. Display only; every word is shown as plain text.
- `glb_audit.py` and the window's **Check my 3D models** button: a read-only check of `.glb` files against a phone-connection budget.

## 0.10.0

**Internet search and a starter shelf**
- `researcher.py` (opt-in Settings switch, off by default): when nothing stored fits a task, searches GitHub, arXiv and Hacker News with a few generic keywords in the background and files links in the Wishlist for approval. Allow-listed hosts, https only, size and time limits, daily and per-wish limits, a request log, never your prompt.
- `starter-shelf/` and `library.py seed`: five MIT Scrolltide skills (sources and commits recorded). Restricted-licence builds are not included. Skill packages with several files (`add --kind skill --from-folder`, `show --file`).
- A `reference` kind (links only). The prompt hook now tells the AI to use the best match and mention the other matches to you in one line, and to say when the search found something waiting in the Wishlist.
- Window: "Add the starter skills" button and the research switch.

## 0.9.0

**The library grows by itself, with you approving**
- The library now holds **skills** (a SKILL.md an AI loads when it matches) and **techniques** (a short saved how-to) as well as tools. `library.py propose` files one in the waiting area; `show` prints an approved one after checking it is unchanged. Duplicates, bad sizes, invisible characters and a skill whose name does not match its front matter are refused.
- **Wishes** (`gaps.py`): when you send a task and nothing stored fits, the prompt hook records the keywords (never your words) and, once per chat, tells the AI to propose a reusable item after it researches. A wish crosses itself off when the library can answer it.
- **Wishlist** in the window: wishes most asked first, every proposal waiting for your OK with its text and approval box, and the numbers.
- **MCP server** (`mcp_server.py`, `enable_hooks.py --mcp`, switches in Settings): Claude Code and Gemini CLI can find, show, propose, list wishes and read stats directly; Codex gets a one-line command. It cannot approve, run, remove or switch on anything. `.mcp.json` is protected from AI edits.
- **Stats** (`stats.py`): real counts; token savings are labelled estimates and measured savings say "unmeasured".
- New Settings switches: ask the AI to save what it learns, and MCP per AI tool.

## 0.8.0

**Everything switchable, and every AI tool**
- `prompt_hook.py` adds a short, labelled note from your saved answers and stored tools when you send a prompt; silent when nothing fits.
- `enable_hooks.py` installs the hooks for Claude Code (guards and lookups), Codex (`.codex/hooks.json`) and Gemini CLI (`.gemini/settings.json`), shows the change first, and can remove it.
- The window has a Settings section: the prompt hook, the lookups, the design note, the toolkit in each AI tool, and every stored library tool as on/off switches. Switched-off tools are never offered or run.

**Design library (`design_library.py`, `design-library/`)**
- Your taste rules and five project profiles, with dead local paths fixed and the missing files listed in `EXTERNAL-SOURCES.md` instead of guessed. Open decisions (font rights, CDN scripts, palette scope) are in `OPEN-ITEMS.md`.
- `brief PROJECT` and `layout PROJECT` load one profile and its placement rules; `outline PAGE.html` makes a wireframe of any page; `similar` finds the closest project layout; `check` finds dead paths, unverified claims and colours borrowed from another project. Wireframes of the three example site mockups are included.
- The prompt hook points the AI at the right profile for UI prompts; an AI must ask before changing the library.
- `design_scan.py` now reads and updates this library, and no longer crashes (a missing import).

**Supplied design files:** the Mona Sans and Outfit fonts (open licence, checked in the font files), the mug photo and its credit, the crisp-lighting set (SPEC, lights.css, preview pictures), the debox base CSS, the three specs, seven approved mockup pictures and the official example site logo, with per-project `REFERENCES.md` that `layout PROJECT` prints. Third-party code and agent instruction files from the supplied zips were left out.

**Material map (`material_map.py`, `design-library/MATERIALS.md`):** one material description to three.js, glTF, Blender and CSS, with a rendered reference picture of every setting (built from the tool's own numbers; nothing copied from Apple's header).

**Second pass over the left-out folders (opened and read, not skipped by name):** imported additional layout plans, per-page fix lists, scroll-story mockups, reference switcher patterns, site CSS, scan probes, and icon concepts. New `tools/design_rules.py` is a general-purpose UI source checker (folders and baseline are yours). Left out: BreezeVoiceDesign (audio, not visual design), Open-AI-Design-Agent (a hosted-API app with its own agent files), and the variant switcher's app-bound store, bridge and capture code.

**A more practical window:** side navigation (top bar on a phone) with the current section marked; results now open under the section you pressed; new sections for Design and looks (design library briefs, material surfaces with a colour swatch, a count of design-rule breaks in your own code), an "Everything it does" index of every feature with search, Open buttons where the window can do it and copy-command buttons where it can't. Scroll-tide motion: a scroll-progress bar and sections that ease in, done with CSS only and switched off for reduced motion. The new actions are read-only; approving, writing files and running arbitrary commands still are not offered by the window.

**Windows setup fix:** Windows reports a closed input as a keyboard, so Set up crashed on "Type yes once you have read them" whenever the project had AI instruction files. The window now never asks init a question, and a missing answer is never treated as approval.

**Hooks on Windows:** the hooks were written with `python3`, which on Windows is often a Store stub that does nothing, so no hook ran and the toolkit looked switched off. On Windows the hooks now use the exact Python that set them up. The design note also names the tools folder as it really is (for example `toolkit/tools/`).

**Element maps:** `element_map.cjs` records a page's real elements (position, size, text, colour, font, radius) from its HTML and CSS, `design_spec.py summary` reads one as a layout and `compare` lists what a build misses, moves, resizes or restyles against a reference. Maps of the supplied HTML mockups are in `design-library/profiles/*/specs/`, and `layout PROJECT` lists them. Mockups that are only pictures have no map until their source is supplied. Fixed the mockups' broken links to their stylesheet, fonts and photo.

**Review fixes:** ordered answer-cache keys, push-guard bypasses, Bash approval holes, path-safe window requests, core-only installs, strict gate marker, archive-bomb limits.

## 0.7.0

**Automatic lookup (`lookup_hook.py`)**
- A Claude Code hook around `WebSearch`. Before the search it checks approved tools (two matching words needed) and saved answers; a fresh hit is handed to Claude with its age and "not verified" label and the search is held. It asks only once per question for 10 minutes: repeating the search lets it through, so it cannot trap anyone.
- After a search it saves the result as an unverified `search` answer (14 days), with the links it found as sources. Private-looking content is never saved.
- Fails open on any error (it is an optimizer; `agent_hooks.py` stays the fail-closed guard). `.toolkit/lookup.json` turns it off or widens it to other tools.
- `templates/hooks/claude-settings.example.json` registers it; the health check reports whether it is on; docs and guide explain it.

## 0.6.0

**Answer cache (`answer_cache.py`)**
- `gemini_cli.py ask` and `research` check saved answers first. A hit needs no API key and no network, and prints its age and whether a person checked it. Every new answer is saved. `--fresh` asks again; offline with an expired answer you get it with a warning instead of an error.
- Reworded questions match (Jaccard >= 0.8), but a different number or version never does ("python 3.12" is not "python 3.9").
- Answers and questions that look like passwords, keys, emails or private data are never saved. Time limits: research 30 days, ask 90; stale answers are not served silently.
- `lookup` checks stored tools (library) first, then saved answers. `stats` estimates tokens not re-paid. `prune`, `forget`, `list`.
- Verifying an answer is a person's job (hook blocks agents; window has a "Mark as checked" box). Health check reports stale and unchecked answers.

## 0.5.0

**Tool library (`library.py`)**
- Fetch a tool once (`add --url`, https only, size-capped) or copy a folder (`--from-folder`, no network). It waits in `_pending/` and cannot run.
- `review` lists the files and points out what to read (network use, starting programs, encoded blobs, deleting files, credentials). A person approves by typing `yes`.
- Approval pins every file by SHA-256. `use` and `verify` refuse a tool whose files changed, gained a file, or whose pin was edited.
- Downloads are written by the script itself: path traversal, absolute paths, links inside archives, oversized archives and non-https links are refused. A licence is required (permissive list, or `--allow-licence`).
- `find` answers offline from approved tools and logs hits and misses; `stats` shows how often the library saved a search.
- Agents cannot approve or remove tools (hook); adding asks a person. The AGENTS template says to look in the library first.
- The window has a Tool library section that shows what waits, what to read, and an approve box. The health check flags waiting tools, tampered tools and a library that rarely has what is asked for.

## 0.4.0

**A redesigned window, found by using the toolkit's own checks and screenshots**
- One highlighted "Do this next" step instead of four equal buttons; steps show Done / Do this next / Later.
- The approve box sits directly under the files it refers to; each action offers the next step.
- Approving AI rules is never handed to an AI, and the review screen no longer tells you to open the screen you are on.
- Design rules enforced: tokens only, 44px targets, no pill shapes, disabled buttons say why; the page passes ROAST and ROAST RENDER.
- Fixed: folder names with quotes or backslashes could break (or inject into) the page.

**Stays effective**
- `docs/HOW-IT-WORKS.md` and `docs/KEEP-IT-EFFECTIVE.md`: the idea, every piece, what leaves your computer, what it cannot do, and a routine for the whole life of a project, with signs it is decaying.
- Health check (`toolkit.py health`, and a button): save guard installed, Claude Code enforced or only asked, last check age, rules approved, checklist behind the project, silenced warnings piling up, second-AI usefulness.
- "How it works, and what to do when" is inside the window and in `toolkit.py guide`. A test fails if a tool is missing from the docs.

## 0.3.0

**Friendly front door**
- `toolkit.py` (new): one command with a menu (`setup`, `check`, `review`, `ready`, `open`). Every result is plain words: what happened, why it matters, what to do. Problems come with a message to paste to your AI.
- `toolkit_ui.py` + `toolkit_ui.html` (new): a point-and-click window in your browser. Local only (127.0.0.1, secret link, fixed actions), big buttons, keyboard- and screen-reader-friendly; it passes ROAST and ROAST RENDER.
- `Start-Toolkit.bat` / `.command` / `start-toolkit.sh`: double-click launchers that open it, and open the Python download page if Python is missing.
- KINGSGUARD no longer fails a project that has no AI instruction files yet.

## 0.2.0

Forked from KingsAndCoffee-dev/project-toolkit (MIT, one commit at the time of the fork). Changes:

**Rules are enforced, not just requested**
- `agent_hooks.py` (new): a Claude Code PreToolUse hook. Denies reading `.env`/keys/certificates, force-pushes, `curl | sh`,
  and pushes that do not follow a passing full gate on the exact commit (under an hour old). Asks a person before edits to
  instruction files, `gate.json` and `ROUND-TABLE.md`. Fails closed on unreadable input.
- `gate.py` now records `.toolkit/last-gate.json` (head, dirty, full, passed) for the hook.
- `templates/hooks/` (Claude settings, git pre-commit) and `templates/ci/kingsguard.yml` (fail a PR on unreviewed instruction edits).
- `house_blend.py` (new, was "planned"): generates `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` from one `AI-RULES.md`; `--check` catches drift.

**Tests and CI**
- Unit tests for KINGSGUARD, ROUND TABLE, SAFE PUSH (including a real typed-yes push through a pseudo-terminal), agent hooks, HOUSE BLEND,
  INIT, NETWORK AUDIT, ROAST, REVIEW TRIGGER, THE COURT and ROAST RENDER. `gate_test.py` ran zero tests before; it is now a real test.
- `first_pour.py` fails if a test file runs no tests, and prints optional tools as "optional, missing" instead of failing.
- CI runs the full suite on Linux/macOS/Windows with Python 3.9 and 3.13, plus a Playwright job.
- Versioned: `VERSION`, this changelog.

**ROAST**
- `ui_render.cjs` (new): renders the page in a headless browser and checks contrast, tap targets under 44px, overflow at three widths and
  keyboard focus rings; `--shots DIR` saves screenshots.
- `ui_check.py`: severity labels, `roast-ignore` comments and `.toolkit/ui-ignore.json`.

**Multi-AI**
- THE COURT is advisory: it never edits the rules file unless a person runs `--approve S1,S2` (or `--auto-apply`). `--max-reviewers`
  caps cost; every run is logged to `.toolkit/rules-court/log.jsonl`. `main()` split into small functions.
- `review_trigger.py` (new): a script decides when a second AI must review (deletes, security/rules files, risky commands, big diffs) and
  `stats` tells you whether the reviewer ever finds anything.

**Portability and setup**
- `init.py` (new): detects npm tests, ESLint, build folders, Python tests and front-end source; writes `gate.json`; records the
  KINGSGUARD baseline only after you confirm; `--hooks` installs a pre-commit hook; `--install DEST --profile core|agents|site|all`.
- The AgentMonitor path in BARISTA is now a setting. The Wix hand-off moved to `site-kit/addons/wix-velo/`.
- `network_audit.py` + `network_allow.json` (new): every tool that can reach a network must be declared and say so in a `CONTACTS:`
  header. This found three undeclared ones (BUTTON MAP, SAFE PUSH, and the new ROAST RENDER); the README now lists all of them.
