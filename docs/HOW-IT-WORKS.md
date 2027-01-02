# How it works

This page explains the toolkit in plain words, apart from the instructions. Read it once. For what to do day to day,
see [KEEP-IT-EFFECTIVE.md](KEEP-IT-EFFECTIVE.md).

## The idea

AI tools write fast, but they do not check themselves, and they can be tricked by hidden text. The toolkit sits
around your project and does three things:

1. **Guards** stop the most costly mistakes before they happen.
2. **Checks** look at the work afterwards and say plainly what is wrong.
3. **Records** show what changed, so a person can decide.

Nothing here uses AI to judge the work, so the same input always gives the same answer. Only a few optional tools
talk to a service (see "What leaves your computer").

## The pieces, in the order you meet them

| Piece | What it is | The mistake it catches |
| --- | --- | --- |
| **The window** (`toolkit_ui.py`) and **menu** (`toolkit.py`) | The friendly front door. Runs everything below and explains the result. | You not knowing what to do next. |
| **Set up** (`init.py`) | Looks at your project, writes a checklist (`gate.json`), installs the save guard. | A checklist that does not match the project. |
| **The checklist** (`gate.py`) | Runs every check and keeps a record of the last run. | Forgetting a check. |
| **Tidy check** (`tree_check.py`) | Looks for broken merges, stray copies and password-looking files. | Sharing a `.env` or a half-merged file. |
| **AI rules guard** (`instruction_check.py`) | Remembers a fingerprint of `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` after you approve them, and warns if they change or hide something. | An AI or a stranger quietly rewriting how your AI behaves. |
| **One rules file** (`house_blend.py`) | Writes all three AI rule files from one `AI-RULES.md`. | Your AIs following different rules. |
| **Agent hooks** (`agent_hooks.py`) | Makes Claude Code obey: no password files, no force-pushes, no push without a fresh passing check, ask before editing rule files. | Rules that were only ever a suggestion. |
| **Password scan** (`secret_scan.mjs`) | Looks in a folder about to be published. | Shipping a key. |
| **Lint ratchet** (`lint_ratchet.py`) | Lets code-style problems go down, never up. | A slow slide in quality. |
| **Log search** (`log_search.py`) | Finds one line in work logs, reports and DSM job results (SQLite FTS5, built in memory). | Rereading whole files to find one line. |
| **Code check** (`code_check.py`) | Flags risky lines in a model's draft, file or diff: eval, shell, TLS off, keys, deletes, raw HTML. Rules in `code_rules.json`. | Unsafe drafts slipping in. |
| **Design checks** (`ui_check.py`, `ui_render.cjs`, `design_scan.py`, `box_map.cjs`, `button_map.cjs`, `equal_access.py`, `renderlint.py`, `lighthouse_ci.py`, `linkinator_check.py`, `openseo_check.py`, `_design_cli.py`) | Read the code, and look at the real page for contrast, tap size, overflow, focus, WCAG 2.2, lab scores, live links, and SEO tags. The five new wrappers call a CLI already on the computer and do not install it. | Pages that look generic or cannot be used. |
| **Push control** (`round_table.py`, `safe_push.py`, `merge_check.py`) | Decides whether work may go out, asks you to type `yes`, never force-pushes. | Pushing something large or sensitive by accident. |
| **Second opinion** (`review_trigger.py`, `rules_court.py`) | A script decides when another AI must look, and logs whether that ever helps. Rule suggestions are advice; a person picks. | Costly mistakes that one AI misses, without paying for reviews that find nothing. |
| **Tool library** (`library.py`) | A shelf of tools you fetched once, read, approved and pinned by fingerprint. They run offline, and `find` answers "do I already have a tool for this?" before you spend tokens asking an AI. | Re-asking an AI for something a script already does; a stored tool quietly changing; an AI installing code on its own. |
| **Answer cache** (`answer_cache.py`, used by `gemini_cli.py`) | Saves every answer you paid for. Asking again is served from disk with no key and no network, labeled with its age and "not verified". `lookup` checks stored tools first, then saved answers. | Paying for the same answer twice, and trusting an old or unchecked answer without knowing it. |
| **Automatic lookup** (`lookup_hook.py`) | A Claude Code hook around every web search. Before: it looks in your approved tools and saved answers and hands Claude what it finds instead of searching (once; repeating the search lets it through). After: it saves the result as an unverified answer for 14 days. It fails open, so it can never block anyone. | Paying for a search you already did, without anyone having to remember to look first. |
| **Do first** (`do_first.py`) | The prompt hook runs the clear, read-only asks itself (git status, file lists, disk space, folder map, toolkit search; tests and the gate in a toolkit folder), drafts from a named file when a local model is loaded, and queues one Antigravity research job that still waits for approval. 10 second limit. Off: `"do_first": false` in `.toolkit/lookup.json`. | Claude spending tokens on checks a script can do. |
| **Design library** (`design_library.py`, the `design-library/` folder) | Your taste rules plus one design profile per project, and wireframes of approved pages. `brief PROJECT` prints only the taste rules and that one profile, `layout PROJECT` the placement rules and wireframes, `outline PAGE.html` a wireframe of any page, `similar PAGE.html` the closest project layout, `check` finds dead paths, outside web addresses, unverified claims and one project's colours leaking into another. A person approves every change to it; the prompt hook points the AI at the right profile when a prompt is about UI. | Designs that match each project instead of a generic look, at a few thousand tokens instead of the whole folder. |
| **Design picker** (`design_pick.py`) | Points an AI at one matching DESIGN.md guide when a prompt is about screens or looks, and `init.py --design NAME` puts the chosen one in a new project. The guides are a folder on your own computer (`$DSM_DESIGNS`, or `designs/awesome-design-md/design-md` above the project), not part of this repo. |
| **The window** (`toolkit_ui.py`) | Side navigation, results under the section you pressed, a searchable index of every feature, and read-only design, material and design-rule views. Only a fixed list of actions can run; it never runs commands you type or an AI sends. | Everything in one place without a terminal. |
| **Element maps** (`element_map.cjs`, `design_spec.py`) | Records a page's real elements, each one's position, size, text and key styles, from the HTML and CSS instead of a picture. `compare` checks your build against a saved map and lists what is missing, moved, resized or restyled. Maps of the supplied mockups live in `design-library/profiles/*/specs/`. | Build to exact placement and styling, and prove it, instead of matching a screenshot by eye. |
| **Wishlist** (`gaps.py`, the window's Wishlist) | When you send a task and nothing stored fits, it notes the keywords (never your words) as a wish and, once per chat, tells the AI to propose what it learns. The Wishlist shows the wishes, most asked first, and every proposal waiting for your OK. A wish disappears once the library can answer it. | The library grows toward what you really ask for, and every addition has been read by a person. |
| **Start page and guided setup** (the window's first screen) | Asks whether this is a New project or an Existing project, and lists projects you opened before. A new project: it makes the folder, sets it up, switches on your AI tool, offers the starter skills, and shows what is in place. An existing project: it checks the folder, sets it up, has you read and approve its AI rule files, then the same last steps. Your recent projects are kept in a small file in your own home folder (`.project-toolkit/recent.json`), never in a project and never sent anywhere. | A first-time user is walked through one step at a time; a returning user is one click from their project. |
| **Live progress** (`activity.py`, the window's Live progress panel) | An AI writes its plan and ticks each phase; the toolkit adds a plain line whenever it offers an item, an AI reads or proposes something, you approve, or a search runs. The window refreshes by itself. It can also read a build plan folder (`activity.py stages`) so its stages show as phases. It is a display only and holds names and status, never your prompts or file contents. | You can see what the AI and the toolkit are doing together, and where a big job stands. |
| **Site weight check** (`site_budget.py`) | Measures a built web page from its files against a phone budget (default numbers: 500 KB up front, 60 KB of JavaScript, a 150 KB hero picture, 2 pinned sections). Flags scripts loaded from other sites, fonts with no font-display, no reduced-motion rule, video and WebGL. It reads files only; real timings (LCP, INP, CLS) still need a browser run. | A heavy page is caught before launch, with the fix named. |
| **3D model check** (`glb_audit.py`, the window's Design section) | Reads `.glb` files without running anything and says whether each is light enough for a phone connection: size, triangles, texture size, compression, outside links, and text that looks like instructions to an AI. | You find out a 3D truck is 12 MB before it ruins the page, not after. |
| **Internet search** (`researcher.py`, Settings switch, off by default) | When nothing stored fits a task and you have switched it on, a few generic keywords (never your prompt, files or names) go to GitHub, arXiv and Hacker News in the background. Results are filed as links in your Wishlist; nothing is used until you approve. Every request is logged in `.toolkit/research-log.jsonl`; limits are one search per wish a week and 12 a day. | The library learns about tools and papers you did not know to ask for, without an AI spending tokens on it. |
| **Article reading** (`deep_reader.py`) | Part of internet search: reads public article pages, has the free local model score each find 0 to 10 with a reason, and throws out junk. You see why in the dashboard. | Only relevant finds are kept, and you can check the judgement. |
| **Clean up** (`tidy.py`, button in the dashboard) | Sorts everything stored into category summary files in `.toolkit/organized/`. Nothing is deleted, moved or approved. | One place to look for programs, projects and rules. |
| **Image tools** (`edge_clean.py`, `image_batch.py`, `slice_sheet.py`, `art_blank.py`) | `image_batch.py` sends a prompt file to GPT through Codex, one image per section, with reference pictures (`--start` only; it uses the ChatGPT plan). `edge_clean.py` gives transparent artwork one smooth single-colour outline and removes haze and specks, offline with numpy. `slice_sheet.py` cuts a transparent sheet into one PNG per item. | Image work and cleanup run as code, not as model reading and editing. |
| **Tool first** (`tool_first.py`, `context_file.py`, `catalogue.py`, `outgoing.py`, `web_get.py`, `screenshot.cjs`) | A prompt hook can call `tool_first.py`: it splits the prompt into asks and matches each to a stored tool. `context_file.py` saves a big prompt word for word in `.toolkit/context/` (never tracked by git) and searches for the asks no tool covers. `outgoing.py` lets only words listed in `search_words.txt` leave the computer; `web_get.py` spaces, retries and caches requests; `catalogue.py` keeps finds, marked unreviewed, for every project on this computer. `screenshot.cjs` pictures a page and its menus with the Chrome or Edge you have. Off switch: `.toolkit/lookup.json` `{"tool_first": false}`. Nothing found is installed or run. | Tools do the work before a paid model does, and a failed search says so. |
| **Starter shelf** (`starter-shelf/`, the window's "Add the starter skills") | Five MIT-licensed web-design skills from the Scrolltide account (scroll sites, shaders, components, page sections, dashboards), with their source commit and licence. Their restricted-licence page builds are left out. Plus five written for this toolkit: handoff, grilling, gate integrity, second look, silent failures. All go to the waiting area; you approve each. | A useful skill set on day one. |
| **Skills and techniques** (`library.py propose`, `show`) | Besides tools, the library keeps skills (a SKILL.md an AI reads when it matches) and techniques (a short saved how-to). An AI can propose one after researching; it waits like a tool and only you can approve it. `find` shows names and summaries only; `show` prints the text after checking it is unchanged. | The next time costs a few lines instead of a new round of research. |
| **MCP server** (`mcp_server.py`, `enable_hooks.py --mcp`) | Lets Claude Code, Gemini CLI and Codex ask the toolkit directly: find, show, propose, gaps and stats. It cannot approve, run or remove anything. | The AI uses the library without shell commands, in every AI tool. |
| **Stats** (`stats.py`) | Real counts of lookups answered offline, items used, proposals and wishes. Token savings are labelled estimates and measured savings say "unmeasured". | You can see whether the library earns its keep. |
| **Design rules check** (`design_rules.py`) | Reads CSS/TS/TSX source and counts breaks of the project's own rules: off-ladder or pill corner radii, hard-coded colours, gradients, emoji, marketing filler, wrong fonts, native checkboxes, animation without reduced-motion. A saved baseline lets old findings stand but fails any new one; `--update` can only lower it. | New work cannot quietly drift from the design while old code is cleaned up over time. |
| **Material map** (`material_map.py`, `design-library/MATERIALS.md`) | Describe a surface once (colour, metallic, roughness, clearcoat, sheen, emission, opacity...) and get the same look as three.js settings, a glTF material, a Blender script and a CSS approximation. Refuses typos and out-of-range numbers. The note holds a rendered picture of every setting to choose by eye. | The same material on the web, in 3D and in Blender without re-guessing each one. |
| **Fit check** (`fit_check.js`, run by `screenshot.cjs --fit`) | Lists buttons and text on a web page that are covered, cut off or spilling. | Screen problems are found without checking every element by hand. |
| **Prompt hook** (`prompt_hook.py`) | A Claude Code hook that runs when you submit a prompt. It checks your approved tools and saved answers offline and, only if something fits, adds a short labeled note to what Claude sees. Silent otherwise; it never blocks or rewrites your prompt. | Every new prompt starting with your own shelf already checked, with nobody having to ask. |
| **Settings switches** (the window's Settings section) | Every automatic part as an on/off switch: the prompt hook, the web-search lookup, the toolkit in each AI tool, and each stored library tool. Switching a tool off keeps it on the shelf but never offers or runs it. | Control without editing files; nothing is deleted. |
| **Enable hooks** (`enable_hooks.py`) | One command that adds the toolkit's hooks for Claude Code (all guards and lookups), Codex and Gemini CLI (the prompt hook; both documented hook systems). It writes `.claude/settings.json`, `.codex/hooks.json` or `.gemini/settings.json` (or your home-folder versions), without touching anything else in the file. Shows the change first; `--write` makes it; `--remove` undoes it. A person runs it. | Turning the toolkit on once, instead of editing settings by hand. |
| **Team tools** (`called_it.py`, `house_rules.py`, `todo_batch.py`, `folder_map_sync.py`, `gemini_cli.py`) | A shared to-do list on GitHub, who may do what, batch tasks, a project map, a Gemini helper. | People and AIs stepping on each other. |
| **Honesty checks** (`network_audit.py`, `first_pour.py`) | Prove that only the declared tools go online, and that the toolkit itself works here. | The toolkit not being what it says it is. |
| **Toolbox** (`toolbox.py`) | Finds and runs any toolkit tool, and keeps a script an assistant wrote as a new tool when it looks reusable; the rest are listed with the reason. Tools that can write, send or delete ask first. | Work already solved is not paid for twice. |
| **Chores** (`worklog_add.py`, `chat_search.py`, `idle_convo_audit.py`, `queue_jobs.py`, `msi_run.py`, `contact_sheet.py`) | Add a worklog line, search old chats, find idle chats missing a final reply, read the job queue, run a command on the other computer over SSH, put a folder of pictures on one sheet. | Small repeat jobs done by a script instead of a model. |

## What happens when you press "Check my work"

1. The window asks `toolkit.py` to run the checklist in your project folder.
2. `gate.py` runs each step and writes one log per step under `.toolkit/logs/`, plus a record of the run
   (`.toolkit/last-gate.json`: which commit, passed or not).
3. Each failing step's log is translated into plain sentences: what happened, why it matters, what to do.
4. Problems an AI can fix get a ready-made message to paste. Approving AI rules is never handed to an AI.
5. The agent hook reads that record: a push is allowed only if a full check passed on the exact commit, within the hour.

## What leaves your computer

Nothing, unless you use one of these: `called_it.py` and `house_rules.py` (GitHub), `gemini_cli.py` (Google),
`library.py add --url` (one https download, only when you run it), `rules_court.py` (your own `claude` and `agy`), `safe_push.py` (your git remote, after you type `yes`),
`box_map.cjs`, `button_map.cjs`, `ui_render.cjs`, `equal_access.py`, `renderlint.py`, `lighthouse_ci.py`, `linkinator_check.py`, and `openseo_check.py` (the page you point them at). The window listens only on your own computer,
behind a secret link, and can run only its fixed actions. `network_audit.py` fails if any other tool starts
reaching the network.

## What the lookup hook does to a search, step by step

1. Claude is about to run a web search for "how do I undo my last git commit".
2. The hook looks in your approved tools, then your saved answers (offline, a few milliseconds).
3. Found a fresh answer? The search is held and Claude is shown the answer, how old it is and that no person has checked it.
4. If that does not help, Claude repeats the search. The second attempt within 10 minutes always goes through.
5. After any search that runs, the result is saved (never if it looks like passwords or private data), so next time is free.
6. Any error in the hook lets the search through. Turn it off with `.toolkit/lookup.json`: `{"enabled": false}`.

## What it cannot do

- It cannot tell if your idea is good or your code is correct. It catches common, costly mistakes.
- Its design checks read code and measure pages; a person still has to judge taste.
- It cannot stop someone who deletes it or turns a check off. That is why changes to the checklist and to AI rules
  need a person, and why the health check looks for signs of it being worked around.
- It is only as good as the checklist. If the project grows and the checklist does not, new parts go unchecked.

### Registry, structure, and test templates

- `registry.py` — manages `tools/registry.json`, validates tool IDs/hashes, and regenerates `TOOLS-MENU.md`.
- `icm_layers.py` — scaffolds and validates numbered ICM stage folders (`In / Do / Out / Check`).
- `owner_gate.py` — checks that owner-only or protected paths are not modified without approval.
- `ocr_matrix_template.py` — template for running matrix tests across multiple settings or inputs.
- `settings.py` — reads and writes user preferences (`~/.config/project-toolkit/settings.json`) for the CLI and Web UI.

### Expansion tools

- `token_budget.py` — Estimate context tokens (Agents & rules).
- `context_index.py` — Build and search local SQLite FTS5 cross-repo index (Agents & rules).
- `context_pack.py` — Bundle files for AI (Agents & rules).
- `handoff_note.py` — Draft AI handoff note (Agents & rules).
- `dep_audit.py` — Flag unpinned deps (Project structure).
- `changelog_gen.py` — Draft changelog entries (Project structure).
- `dead_files.py` — Find empty files/dirs (Project structure).
- `complexity_check.py` — Flag oversized functions (Quality gates).
- `sweep_all.py` — Tier-0 cross-repo audit sweep across all active ICM repos (Quality gates).
- `env_check.py` — Match .env.example vars (Quality gates).
- `commit_msg_check.py` — Validate commit style (Quality gates).
- `license_check.py` — Verify repo license (Security & secrets).
- `pii_scan.py` — Catch personal paths/emails (Security & secrets).
- `perm_audit.py` — Flag world-writable files (Security & secrets).
- `flaky_watch.py` — Re-run tests for flakes (Testing).
- `coverage_gate.py` — Enforce min coverage (Testing).
- `smoke_check.py` — Fast CLI smoke check (Testing).
- `a11y_check.py` — Static HTML a11y audit (Web & design).
- `asset_budget.py` — Check image/font sizes (Web & design).
- `link_check.py` — Verify local MD links (Web & design).
- `social_card.py` — generate social preview cards.
- `graphify_all.py` — refresh the local graphify code map of every project in a folder (Project structure).
- `video_frames.py` — transcript and deduplicated keyframes from a YouTube URL or local video (Agents & rules).
- `nano_actuator.py` — Check warm local `icm-actuator` server on startup and offload routine checks (Agents & rules).
- `equal_access.py` — WCAG 2.2 scan through the installed accessibility-checker CLI (Web & design).
- `renderlint.py` — drawn contrast, overflow, overlap, and small text through the installed renderlint CLI (Web & design).
- `lighthouse_ci.py` — lab performance, accessibility, best practices, and SEO scores through `@lhci/cli` (Web & design).
- `linkinator_check.py` — crawl live http(s) links through the installed linkinator CLI (Web & design).
- `openseo_check.py` — title, canonical, social tags, and structured data through the OpenSEO CLI (Web & design).
- `_design_cli.py` — find optional design CLIs already on this computer. Does not install them.
- `ai_router.py` — route coding, media, and review tasks across Local, Gemini, Claude, and ChatGPT/Codex (Agents & rules; multi-AI optional via `--single-ai`).
- `usage_radar.py` — zero-token live quota & cooldown aggregator across `agy`, `codex`, `claude`, `gemini`, `grok`, and `local` (Agents & rules).
- `orchestrator.py` — Hot-Seat Orchestrator chair manager (`chair`), headless worker runner (`run`), and `<350`-token chair handoff (`handoff`) (Agents & rules).
- `_relay.py` — job-folder relay (`ai-dispatch relay new|next|status`): one stage per run, worker picked by quota (Agents & rules).
- `_outcomes.py` — sanitized outcome log (`~/Library/Logs/ai-dispatch/outcomes.jsonl`) and `ai-dispatch scoreboard` summary (Agents & rules).
- `lessons.py` — persistent failure/fix memory (`.toolkit/lessons.jsonl`) and 3x-repeated workflow script-candidate detector (Agents & rules).
- `scoreboard.py` — local SQLite multi-AI performance scoreboard (`.toolkit/scoreboard.db`) feeding pass-rate and cost-tier signals back to `ai_router.py` (Agents & rules).
- `tool_guides.py` — generate, view, and verify Markdown ICM-actuator guides (`docs/tools/*.md`) and direct-run fallbacks for all active tools (Agents & rules).
- `skydive_metrics.py` — local paired baseline tracker (`notes_on` vs `notes_off`) for Skydive Markdown task-note efficiency (Agents & rules).
- `repo_audit.py` — cross-platform (PC & Mac) zero-token Guided Autonomy portfolio auditor, `FOLDER-MAP.md` syncer, `NEXT-ACTIONS.md` queue writer, and native OS schedule installer (`launchd` / Task Scheduler) for Shepherd Protocol.
