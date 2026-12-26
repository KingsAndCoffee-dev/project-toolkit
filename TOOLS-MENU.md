# Toolkit Menu

Generated from `tools/registry.json`. Run `python3 tools/registry.py menu --add` to wire a project.

## Starter Packs

- **python-app**: `T01, T03, T04, T07, T10`
- **static-site**: `T01, T04, T11, T13, T46, T64, T65, T66, T71, T72, T73, T74, T75`
- **icm-project**: `T01, T02, T04, T08, T09, T67, T69`
- **pre-commit**: `T01, T02, T03, T46, T11`

## Agents & rules

| ID | Title | Describer | File |
| --- | --- | --- | --- |
| `T02` | **Rule Inspector** | *Check agent instructions* | `instruction_check.py` |
| `T06` | **Star Archive** | *Offline tool shelf* | `library.py` |
| `T15` | **Roast Master** | *Check house rules* | `house_blend.py` |
| `T16` | **High Court** | *Vet new rules* | `rules_court.py` |
| `T18` | **Agent Hooks** | *Guard agent actions* | `agent_hooks.py` |
| `T19` | **Answer Cache** | *Cache local answers* | `answer_cache.py` |
| `T27` | **Enable Hooks** | *Install AI tool hooks* | `enable_hooks.py` |
| `T29` | **Wish Tracker** | *Log missing tool wishes* | `gaps.py` |
| `T30` | **Gemini CLI** | *Run Gemini helper* | `gemini_cli.py` |
| `T31` | **House Rules** | *Manage shared rules* | `house_rules.py` |
| `T32` | **Lookup Hook** | *Search library on lookup* | `lookup_hook.py` |
| `T34` | **MCP Server** | *Expose toolkit via MCP* | `mcp_server.py` |
| `T36` | **Prompt Hook** | *Match library on prompt* | `prompt_hook.py` |
| `T38` | **Researcher** | *Find reusable skills* | `researcher.py` |
| `T40` | **Round Table** | *Push or hold for review* | `round_table.py` |
| `T49` | **Token Budget** | *Estimate context tokens* | `token_budget.py` |
| `T50` | **Context Pack** | *Bundle files for AI* | `context_pack.py` |
| `T51` | **Handoff Note** | *Draft AI handoff note* | `handoff_note.py` |
| `T67` | **Nano Actuator** | *Offload local tasks cleanly* | `nano_actuator.py` |
| `T70` | **Frame Grab** | *Video transcript and frames* | `video_frames.py` |
| `T77` | **Polite Fetch** | *Fetch with retry limits* | `web_get.py` |
| `T78` | **Find Catalogue** | *Search internet finds* | `catalogue.py` |
| `T79` | **Tool First** | *Match tools per ask* | `tool_first.py` |
| `T80` | **Context File** | *Keep big prompt context* | `context_file.py` |

## Project structure

| ID | Title | Describer | File |
| --- | --- | --- | --- |
| `T05` | **First Light** | *Setup new project* | `init.py` |
| `T08` | **Atlas Sync** | *Update folder map* | `folder_map_sync.py` |
| `T09` | **Star Chart** | *Layer ICM folders* | `icm_layers.py` |
| `T17` | **Live Progress** | *Track plan phases* | `activity.py` |
| `T37` | **Tool Registry** | *Manage toolkit registry* | `registry.py` |
| `T42` | **Toolkit Stats** | *Show usage statistics* | `stats.py` |
| `T43` | **Todo Batch** | *Run AI-TODO batches* | `todo_batch.py` |
| `T44` | **Toolkit CLI** | *Main toolkit launcher* | `toolkit.py` |
| `T45` | **Toolkit UI** | *Local browser dashboard* | `toolkit_ui.py` |
| `T48` | **Toolkit Settings** | *Manage user preferences* | `settings.py` |
| `T52` | **Dep Audit** | *Flag unpinned deps* | `dep_audit.py` |
| `T53` | **Changelog Gen** | *Draft changelog entries* | `changelog_gen.py` |
| `T54` | **Dead Files** | *Find empty files/dirs* | `dead_files.py` |
| `T69` | **Map Room** | *Refresh all code maps* | `graphify_all.py` |
| `T92` | **Log Finder** | *Search work logs, reports and job results for one line* | `log_search.py` |

## Quality gates

| ID | Title | Describer | File |
| --- | --- | --- | --- |
| `T01` | **Tree Bouncer** | *Catch stray files* | `tree_check.py` |
| `T03` | **Ratchet Wrench** | *Stop lint regressions* | `lint_ratchet.py` |
| `T04` | **Airlock Gate** | *Run project checks* | `gate.py` |
| `T07` | **Sidewalk Warden** | *Stop yard shortcuts* | `owner_gate.py` |
| `T21` | **Called It** | *Claim and hand off work* | `called_it.py` |
| `T35` | **Merge Check** | *Verify branch before merge* | `merge_check.py` |
| `T39` | **Review Trigger** | *Flag high-risk diffs* | `review_trigger.py` |
| `T41` | **Safe Push** | *Push only after gate* | `safe_push.py` |
| `T55` | **Complexity Check** | *Flag oversized functions* | `complexity_check.py` |
| `T56` | **Env Check** | *Match .env.example vars* | `env_check.py` |
| `T57` | **Commit Check** | *Validate commit style* | `commit_msg_check.py` |
| `T84` | **Toolbox** | *Find and run tools* | `toolbox.py` |
| `T85` | **Worklog Line** | *Add worklog changelog line* | `worklog_add.py` |
| `T86` | **Chat Search** | *Search old chats* | `chat_search.py` |
| `T87` | **Queue Reader** | *Read job queue* | `queue_jobs.py` |
| `T88` | **Other PC** | *Run command on MSI laptop* | `msi_run.py` |
| `T89` | **Contact Sheet** | *Contact sheet of pictures* | `contact_sheet.py` |

## Security & secrets

| ID | Title | Describer | File |
| --- | --- | --- | --- |
| `T11` | **Vault Scanner** | *Find leaked secrets* | `secret_scan.mjs` |
| `T12` | **Beacon Watch** | *Audit network calls* | `network_audit.py` |
| `T58` | **License Check** | *Verify repo license* | `license_check.py` |
| `T59` | **PII Scan** | *Catch personal paths/emails* | `pii_scan.py` |
| `T60` | **Perm Audit** | *Flag world-writable files* | `perm_audit.py` |
| `T76` | **Outgoing Filter** | *Filter search keywords* | `outgoing.py` |
| `T93` | **Draft Sniffer** | *Find risky code in a model draft or diff* | `code_check.py` |

## Testing

| ID | Title | Describer | File |
| --- | --- | --- | --- |
| `T10` | **Orbit Matrix** | *Test across settings* | `ocr_matrix_template.py` |
| `T28` | **First Pour** | *Run toolkit test suite* | `first_pour.py` |
| `T61` | **Flaky Watch** | *Re-run tests for flakes* | `flaky_watch.py` |
| `T62` | **Coverage Gate** | *Enforce min coverage* | `coverage_gate.py` |
| `T63` | **Smoke Check** | *Fast CLI smoke check* | `smoke_check.py` |

## Web & design

| ID | Title | Describer | File |
| --- | --- | --- | --- |
| `T13` | **Fuel Gauge** | *Check page weight* | `site_budget.py` |
| `T14` | **Hull Inspector** | *Audit 3D models* | `glb_audit.py` |
| `T20` | **Button Map** | *Map clickable buttons* | `button_map.cjs` |
| `T22` | **Design Library** | *Load design profiles* | `design_library.py` |
| `T23` | **Design Rules** | *Check UI source rules* | `design_rules.py` |
| `T24` | **Design Scan** | *Scan UI against profile* | `design_scan.py` |
| `T25` | **Design Spec** | *Compare layout specs* | `design_spec.py` |
| `T26` | **Element Map** | *Record page elements* | `element_map.cjs` |
| `T33` | **Material Map** | *Map surface materials* | `material_map.py` |
| `T46` | **UI Check** | *Check UI rules in code* | `ui_check.py` |
| `T47` | **UI Render** | *Inspect rendered pages* | `ui_render.cjs` |
| `T64` | **A11y Check** | *Static HTML a11y audit* | `a11y_check.py` |
| `T65` | **Asset Budget** | *Check image/font sizes* | `asset_budget.py` |
| `T66` | **Link Check** | *Verify local MD links* | `link_check.py` |
| `T68` | **Social Card** | *Make social preview cards* | `social_card.py` |
| `T71` | **Equal Access** | *Scan WCAG 2.2 in a browser* | `equal_access.py` |
| `T72` | **Renderlint** | *Check drawn contrast and overflow* | `renderlint.py` |
| `T73` | **Lighthouse CI** | *Lab performance and SEO scores* | `lighthouse_ci.py` |
| `T74` | **Linkinator** | *Crawl live page links* | `linkinator_check.py` |
| `T75` | **OpenSEO** | *Check title, social tags, JSON-LD* | `openseo_check.py` |
| `T81` | **Screenshot** | *Screenshot menus and buttons* | `screenshot.cjs` |
| `T82` | **Edge Cleaner** | *Clean image edges, outlines, halos* | `edge_clean.py` |
| `T83` | **Image Batch** | *GPT/ChatGPT images, concept sheets, UI kits* | `image_batch.py` |
| `T90` | **Sheet Slicer: split sheets into separate transparent PNGs** | *Split, cut sheets into separate transparent PNG pieces* | `slice_sheet.py` |
| `T91` | **Art Blanker: blank button frames and bare icons from labelled art** | *Remove baked-in text from buttons and panels, strip icon name plates, recolour* | `art_blank.py` |
