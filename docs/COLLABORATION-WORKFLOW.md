# Collaboration & Agent Team Workflow

A 60-second guide for human collaborators and their AI agent teams working on shared repositories (`Snooji/*`, `akujibuilds-hub/*`, `KingsAndCoffee-dev/*`).

## 1. Cold-Start Order (Lowest Tokens, Zero Guesswork)
1. Read **`CONTEXT.md`** — 3-line North Star Goal, repo tier, and where tasks live.
2. Read **`AGENTS.md`** — repo-specific commands, boundaries, and verify steps.
3. If `icm/INDEX.md` exists, read only the active stage card (`In / Do / Out / Check`).
4. Check **`graphify-out/graph.json`** (if present) before broad file greps.

## 2. Two Repo Tiers
| Rule | Shared Repos (`Snooji/*`, `akujibuilds-hub/*`) | Solo Repos (`KingsAndCoffee-dev/*`) |
| --- | --- | --- |
| **Branching** | **PR-only** to `main` (never push directly) | Direct push to `main` OK after checks pass |
| **Reviewers** | Auto-assigned via `.github/CODEOWNERS` | Optional |
| **Task Tracking** | **GitHub Issues** (shared source of truth) | `~/AI-TODO.md` + `_shared/plan.md` |
| **CI** | `.github/workflows/hygiene.yml` on every PR | Same |

## 3. PR & Commit Standards
- Fill out `.github/PULL_REQUEST_TEMPLATE.md` (**Goal**, **What Changed**, **How Verified**).
- Keep PRs small and scoped; delete head branches after merge.
- Commit `CONTEXT.md`, `_shared/`, and `icm/` alongside code whenever they hold real decisions.
- Never commit secrets, `.env` files, `CREDENTIALS.txt`, or `v2`/`backup`/` 2` file copies.

## 4. Local Verification (0 Cloud Tokens)
- Run repo verify commands listed in `AGENTS.md` before opening a PR.
- On Stephen's Mac, `~/bin/repo-audit --sync` checks all repos in <1s and keeps `~/FOLDER-MAP.md` current.
