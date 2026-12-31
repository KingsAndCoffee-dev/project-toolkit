# Toolkit Menu

Generated from `tools/registry.json`. Run `python3 tools/registry.py menu --add` to wire a project.

## Starter Packs

- **python-app**: `T01, T03, T04, T07, T10`
- **static-site**: `T01, T04, T11, T13, T46, T64, T65, T66, T71, T72, T73, T74, T75`
- **icm-project**: `T01, T02, T04, T08, T09, T67, T69`
- **pre-commit**: `T01, T02, T03, T46, T11`

## Agents & rules

| ID | Title | Describer | File | Guide |
| --- | --- | --- | --- | --- |
| `T02` | **Rule Inspector** | *Check agent instructions* | `instruction_check.py` | [guide](docs/tools/instruction_check.md) |
| `T06` | **Star Archive** | *Offline tool shelf* | `library.py` | [guide](docs/tools/library.md) |
| `T107` | **Do First** | *Run read-only checks for a prompt before the assistant sees it* | `do_first.py` | [guide](docs/tools/do_first.md) |
| `T15` | **Roast Master** | *Sync AI-RULES.md to AGENTS/CLAUDE/GEMINI* | `house_blend.py` | [guide](docs/tools/house_blend.md) |
| `T16` | **High Court** | *Vet new rules* | `rules_court.py` | [guide](docs/tools/rules_court.md) |
| `T18` | **Agent Hooks** | *Guard agent actions* | `agent_hooks.py` | [guide](docs/tools/agent_hooks.md) |
| `T19` | **Answer Cache** | *Cache local answers* | `answer_cache.py` | [guide](docs/tools/answer_cache.md) |
| `T27` | **Enable Hooks** | *Install AI tool hooks* | `enable_hooks.py` | [guide](docs/tools/enable_hooks.md) |
| `T29` | **Wish Tracker** | *Log missing tool wishes* | `gaps.py` | [guide](docs/tools/gaps.md) |
| `T30` | **Gemini CLI** | *Run Gemini helper* | `gemini_cli.py` | [guide](docs/tools/gemini_cli.md) |
| `T31` | **House Rules** | *GitHub collaborator permissions checklist* | `house_rules.py` | [guide](docs/tools/house_rules.md) |
| `T32` | **Lookup Hook** | *Search library on lookup* | `lookup_hook.py` | [guide](docs/tools/lookup_hook.md) |
| `T34` | **MCP Server** | *Expose toolkit via MCP* | `mcp_server.py` | [guide](docs/tools/mcp_server.md) |
| `T36` | **Prompt Hook** | *Match library on prompt* | `prompt_hook.py` | [guide](docs/tools/prompt_hook.md) |
| `T38` | **Researcher** | *Find reusable skills* | `researcher.py` | [guide](docs/tools/researcher.md) |
| `T40` | **Round Table** | *Push or hold for review* | `round_table.py` | [guide](docs/tools/round_table.md) |
| `T49` | **Token Budget** | *Estimate context tokens* | `token_budget.py` | [guide](docs/tools/token_budget.md) |
| `T50` | **Context Pack** | *Bundle files for AI* | `context_pack.py` | [guide](docs/tools/context_pack.md) |
| `T51` | **Handoff Note** | *Draft AI handoff note* | `handoff_note.py` | [guide](docs/tools/handoff_note.md) |
| `T67` | **Nano Actuator** | *Offload local tasks cleanly* | `nano_actuator.py` | [guide](docs/tools/nano_actuator.md) |
| `T70` | **Frame Grab** | *Video transcript and frames* | `video_frames.py` | [guide](docs/tools/video_frames.md) |
| `T78` | **Tool Guides** | *ICM actuator tool guides* | `tool_guides.py` | [guide](docs/tools/tool_guides.md) |
| `T82` | **Lessons Memory** | *Remember past fixes* | `lessons.py` | [guide](docs/tools/lessons.md) |
| `T83` | **AI Scoreboard** | *Track AI outcomes* | `scoreboard.py` | [guide](docs/tools/scoreboard.md) |
| `T95` | **Polite Fetch** | *Fetch with retry limits* | `web_get.py` | [guide](docs/tools/web_get.md) |
| `T96` | **Find Catalogue** | *Search internet finds* | `catalogue.py` | [guide](docs/tools/catalogue.md) |
| `T97` | **Tool First** | *Match tools per ask* | `tool_first.py` | [guide](docs/tools/tool_first.md) |
| `T98` | **Context File** | *Keep big prompt context* | `context_file.py` | [guide](docs/tools/context_file.md) |

## Project structure

| ID | Title | Describer | File | Guide |
| --- | --- | --- | --- | --- |
| `T05` | **First Light** | *Setup new project* | `init.py` | [guide](docs/tools/init.md) |
| `T08` | **Atlas Sync** | *Update folder map* | `folder_map_sync.py` | [guide](docs/tools/folder_map_sync.md) |
| `T09` | **Star Chart** | *Layer ICM folders* | `icm_layers.py` | [guide](docs/tools/icm_layers.md) |
| `T109` | **Repo Audit** | *Audit local git repositories and optionally refresh the folder map* | `repo_audit.py` | [guide](docs/tools/repo_audit.md) |
| `T110` | **Tidy Up** | *Sort toolkit items into category Markdown files using a local model* | `tidy.py` | [guide](docs/tools/tidy.md) |
| `T17` | **Live Progress** | *Track plan phases* | `activity.py` | [guide](docs/tools/activity.md) |
| `T37` | **Tool Registry** | *Manage toolkit registry* | `registry.py` | [guide](docs/tools/registry.md) |
| `T42` | **Toolkit Stats** | *Show usage statistics* | `stats.py` | [guide](docs/tools/stats.md) |
| `T43` | **Todo Batch** | *Run AI-TODO batches* | `todo_batch.py` | [guide](docs/tools/todo_batch.md) |
| `T44` | **Toolkit CLI** | *Main toolkit launcher* | `toolkit.py` | [guide](docs/tools/toolkit.md) |
| `T45` | **Toolkit UI** | *Local browser dashboard* | `toolkit_ui.py` | [guide](docs/tools/toolkit_ui.md) |
| `T48` | **Toolkit Settings** | *Manage user preferences* | `settings.py` | [guide](docs/tools/settings.md) |
| `T52` | **Dep Audit** | *Flag unpinned deps* | `dep_audit.py` | [guide](docs/tools/dep_audit.md) |
| `T53` | **Changelog Gen** | *Draft changelog entries* | `changelog_gen.py` | [guide](docs/tools/changelog_gen.md) |
| `T54` | **Dead Files** | *Find empty files/dirs* | `dead_files.py` | [guide](docs/tools/dead_files.md) |
| `T69` | **Map Room** | *Refresh all code maps* | `graphify_all.py` | [guide](docs/tools/graphify_all.md) |
| `T81` | **Context Index** | *Local code search* | `context_index.py` | [guide](docs/tools/context_index.md) |
| `T92` | **Log Finder** | *Search work logs, reports and job results for one line* | `log_search.py` | [guide](docs/tools/log_search.md) |

## Quality gates

| ID | Title | Describer | File | Guide |
| --- | --- | --- | --- | --- |
| `T01` | **Tree Bouncer** | *Catch stray files* | `tree_check.py` | [guide](docs/tools/tree_check.md) |
| `T03` | **Ratchet Wrench** | *Stop lint regressions* | `lint_ratchet.py` | [guide](docs/tools/lint_ratchet.md) |
| `T04` | **Airlock Gate** | *Run project checks* | `gate.py` | [guide](docs/tools/gate.md) |
| `T07` | **Sidewalk Warden** | *Stop yard shortcuts* | `owner_gate.py` | [guide](docs/tools/owner_gate.md) |
| `T104` | **Idle Convo Audit** | *Three word describer* | `idle_convo_audit.py` | [guide](docs/tools/idle_convo_audit.md) |
| `T21` | **Called It** | *Claim and hand off work* | `called_it.py` | [guide](docs/tools/called_it.md) |
| `T35` | **Merge Check** | *Verify branch before merge* | `merge_check.py` | [guide](docs/tools/merge_check.md) |
| `T39` | **Review Trigger** | *Flag high-risk diffs* | `review_trigger.py` | [guide](docs/tools/review_trigger.md) |
| `T41` | **Safe Push** | *Push only after gate* | `safe_push.py` | [guide](docs/tools/safe_push.md) |
| `T55` | **Complexity Check** | *Flag oversized functions* | `complexity_check.py` | [guide](docs/tools/complexity_check.md) |
| `T56` | **Env Check** | *Match .env.example vars* | `env_check.py` | [guide](docs/tools/env_check.md) |
| `T57` | **Commit Check** | *Validate commit style* | `commit_msg_check.py` | [guide](docs/tools/commit_msg_check.md) |
| `T77` | **AI Router** | *Route tasks across AIs* | `ai_router.py` | [guide](docs/tools/ai_router.md) |
| `T79` | **Usage Radar** | *Three word describer* | `usage_radar.py` | [guide](docs/tools/usage_radar.md) |
| `T80` | **Orchestrator** | *Three word describer* | `orchestrator.py` | [guide](docs/tools/orchestrator.md) |
| `T84` | **Repo Sweep** | *Audit every repo* | `sweep_all.py` | [guide](docs/tools/sweep_all.md) |
| `T84` | **Toolbox** | *Find and run tools* | `toolbox.py` | [guide](docs/tools/toolbox.md) |
| `T85` | **Worklog Line** | *Add worklog changelog line* | `worklog_add.py` | [guide](docs/tools/worklog_add.md) |
| `T86` | **Chat Search** | *Search old chats* | `chat_search.py` | [guide](docs/tools/chat_search.md) |
| `T87` | **Queue Reader** | *Read job queue* | `queue_jobs.py` | [guide](docs/tools/queue_jobs.md) |
| `T88` | **Other PC** | *Run command on MSI laptop* | `msi_run.py` | [guide](docs/tools/msi_run.md) |
| `T89` | **Contact Sheet** | *Contact sheet of pictures* | `contact_sheet.py` | [guide](docs/tools/contact_sheet.md) |

## Security & secrets

| ID | Title | Describer | File | Guide |
| --- | --- | --- | --- | --- |
| `T11` | **Vault Scanner** | *Find leaked secrets* | `secret_scan.mjs` | [guide](docs/tools/secret_scan.md) |
| `T12` | **Beacon Watch** | *Audit network calls* | `network_audit.py` | [guide](docs/tools/network_audit.md) |
| `T58` | **License Check** | *Verify repo license* | `license_check.py` | [guide](docs/tools/license_check.md) |
| `T59` | **PII Scan** | *Catch personal paths/emails* | `pii_scan.py` | [guide](docs/tools/pii_scan.md) |
| `T60` | **Perm Audit** | *Flag world-writable files* | `perm_audit.py` | [guide](docs/tools/perm_audit.md) |
| `T93` | **Draft Sniffer** | *Find risky code in a model draft or diff* | `code_check.py` | [guide](docs/tools/code_check.md) |
| `T94` | **Outgoing Filter** | *Filter search keywords* | `outgoing.py` | [guide](docs/tools/outgoing.md) |

## Testing

| ID | Title | Describer | File | Guide |
| --- | --- | --- | --- | --- |
| `T10` | **Orbit Matrix** | *Test across settings* | `ocr_matrix_template.py` | [guide](docs/tools/ocr_matrix_template.md) |
| `T105` | **Deep Reader** | *Search and read public web pages to learn a topic and find open-source versions* | `deep_reader.py` | [guide](docs/tools/deep_reader.md) |
| `T28` | **First Pour** | *Run toolkit test suite* | `first_pour.py` | [guide](docs/tools/first_pour.md) |
| `T61` | **Flaky Watch** | *Re-run tests for flakes* | `flaky_watch.py` | [guide](docs/tools/flaky_watch.md) |
| `T62` | **Coverage Gate** | *Enforce min coverage* | `coverage_gate.py` | [guide](docs/tools/coverage_gate.md) |
| `T63` | **Smoke Check** | *Fast CLI smoke check* | `smoke_check.py` | [guide](docs/tools/smoke_check.md) |
| `T85` | **Skydive Metrics** | *Measure note gains* | `skydive_metrics.py` | [guide](docs/tools/skydive_metrics.md) |

## Web & design

| ID | Title | Describer | File | Guide |
| --- | --- | --- | --- | --- |
| `T106` | **Design Pick** | *List, find and copy a design guide from a local collection* | `design_pick.py` | [guide](docs/tools/design_pick.md) |
| `T108` | **Fit Check** | *Find covered, clipped, spilling or undersized elements on a web page* | `fit_check.js` | [guide](docs/tools/fit_check.md) |
| `T13` | **Fuel Gauge** | *Check page weight* | `site_budget.py` | [guide](docs/tools/site_budget.md) |
| `T14` | **Hull Inspector** | *Audit 3D models* | `glb_audit.py` | [guide](docs/tools/glb_audit.md) |
| `T20` | **Button Map** | *Map clickable buttons* | `button_map.cjs` | [guide](docs/tools/button_map.md) |
| `T22` | **Design Library** | *Load design profiles* | `design_library.py` | [guide](docs/tools/design_library.md) |
| `T23` | **Design Rules** | *Check UI source rules* | `design_rules.py` | [guide](docs/tools/design_rules.md) |
| `T24` | **Design Scan** | *Scan UI against profile* | `design_scan.py` | [guide](docs/tools/design_scan.md) |
| `T25` | **Design Spec** | *Compare layout specs* | `design_spec.py` | [guide](docs/tools/design_spec.md) |
| `T26` | **Element Map** | *Record page elements* | `element_map.cjs` | [guide](docs/tools/element_map.md) |
| `T33` | **Material Map** | *Map surface materials* | `material_map.py` | [guide](docs/tools/material_map.md) |
| `T46` | **UI Check** | *Check UI rules in code* | `ui_check.py` | [guide](docs/tools/ui_check.md) |
| `T47` | **UI Render** | *Inspect rendered pages* | `ui_render.cjs` | [guide](docs/tools/ui_render.md) |
| `T64` | **A11y Check** | *Static HTML a11y audit* | `a11y_check.py` | [guide](docs/tools/a11y_check.md) |
| `T65` | **Asset Budget** | *Check image/font sizes* | `asset_budget.py` | [guide](docs/tools/asset_budget.md) |
| `T66` | **Link Check** | *Verify local MD links* | `link_check.py` | [guide](docs/tools/link_check.md) |
| `T68` | **Social Card** | *Make social preview cards* | `social_card.py` | [guide](docs/tools/social_card.md) |
| `T71` | **Equal Access** | *Scan WCAG 2.2 in a browser* | `equal_access.py` | [guide](docs/tools/equal_access.md) |
| `T72` | **Renderlint** | *Check drawn contrast and overflow* | `renderlint.py` | [guide](docs/tools/renderlint.md) |
| `T73` | **Lighthouse CI** | *Lab performance and SEO scores* | `lighthouse_ci.py` | [guide](docs/tools/lighthouse_ci.md) |
| `T74` | **Linkinator** | *Crawl live page links* | `linkinator_check.py` | [guide](docs/tools/linkinator_check.md) |
| `T75` | **OpenSEO** | *Check title, social tags, JSON-LD* | `openseo_check.py` | [guide](docs/tools/openseo_check.md) |
| `T76` | **Box Map** | *Find nested boxes* | `box_map.cjs` | [guide](docs/tools/box_map.md) |
| `T81` | **Screenshot** | *Screenshot menus, find cut-off or covered layout* | `screenshot.cjs` | [guide](docs/tools/screenshot.md) |
| `T82` | **Edge Cleaner** | *Clean image edges, outlines, halos* | `edge_clean.py` | [guide](docs/tools/edge_clean.md) |
| `T83` | **Image Batch** | *GPT/ChatGPT images, concept sheets, UI kits* | `image_batch.py` | [guide](docs/tools/image_batch.md) |
| `T90` | **Sheet Slicer: split sheets into separate transparent PNGs** | *Split, cut sheets into separate transparent PNG pieces* | `slice_sheet.py` | [guide](docs/tools/slice_sheet.md) |
| `T91` | **Art Blanker: blank button frames and bare icons from labelled art** | *Remove baked-in text from buttons and panels, strip icon name plates, recolour* | `art_blank.py` | [guide](docs/tools/art_blank.md) |
