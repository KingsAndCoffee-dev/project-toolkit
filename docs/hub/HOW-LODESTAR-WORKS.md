<p><img src="../../hub/dsm/ui/logo.png" alt="Lodestar logo" width="72"></p>

# How Lodestar works, start to finish

Lodestar is one page on your own computer (run by the DSM program, in [`hub/dsm`](../../hub/dsm)). You say what you want. A free local AI asks a few questions, the best-suited AI takes the lead in the same chat, and after one press of **Go** it builds the project with a team.

![Seven steps from an idea to a finished project](lodestar-journey.svg)

## What it looks like
These use made-up projects.

**Home:** both computers, what waits for you and what each project is doing.

![Lodestar Home](screens/home.jpg)

**A project:** the chat with the lead, its tasks, and the name and tabs kept at the top right.

![A project page](screens/project.jpg)

**The menu on each project:**

![The project menu](screens/menu.jpg)

## 1. Start
- **New idea:** type it in the box under Projects.
- **Existing folder:** pick it from the list. Its notes are read; nothing changes until Go.

## 2. Questions and choosing a lead
The free local model asks one question at a time (each can be skipped). It then reads current public benchmark results and suggests Claude, Codex or Antigravity, with the numbers. You can name a different one.

## 3. Plan, then Go
The lead can only read at this point. It says back what it will build, what it leaves out, the order and how it will check the result. **Go** is one approval for work inside that project folder, including helpers.

## 4. Build as a team
![The lead shares jobs through TEAM.md](lodestar-team.svg)

- The plan is a checklist in `PLAN.md`; progress is in `WORKLOG.md`.
- `TEAM.md` records who has which job and files, so two never edit the same file.
- The lead hands work to up to two Codex or Antigravity helpers, to cheaper subagents and to the free local model. When one finishes, its work is checked and it gets the next task.
- What was learned goes to `LEARNED.md` and is read before researching again.
- A queued **team edit** job lets Codex or Antigravity edit a folder outside a lead chat, after your approval.

## 5. Stay in charge
![What runs alone, what asks and what never happens](lodestar-safety.svg)

## 6. Watch and steer
| On screen | What it does |
|---|---|
| Home | Both computers, what each project is doing, plan use, Stop |
| ⋮ menu on a project | Open folder, chat, preview, log, usage, quick message, move the lead, show plan |
| Project page | Name, buttons and tabs stay at the top right while the chat scrolls |
| Preview | The project's pages on a separate local address, so they cannot reach the dashboard |
| Usage warning | A pop-up from 80% of a plan limit, with ways to move the work; keep going up to 95% |
| Automatic hand-over | At 95% of the lead's limit, another AI takes over with the plan and notes |
| Update | Tests the new version, pauses leads at a safe point, installs, restarts and resumes them |

## Two computers
![The main PC and the second PC](lodestar-computers.svg)

## Run it
You need Windows, Python 3.12 or newer, and whichever of the Claude, Codex and Antigravity programs you use (each signed in by you).

```powershell
python hub\dsm\run.py serve
```

Then open http://127.0.0.1:8770 and press **Connect this PC** under Setup.

## What is checked, and what is not
- 301 tests pass in the working copy, using fake AI programs. In this folder layout 268 pass; 33 expect files that live elsewhere in the full setup (hooks and the toolkit).
- Real Codex and Antigravity edits have been tried on test files.
- Not yet tried for real: a whole build by a lead with helpers, and an update while a project is running.
- Antigravity can edit files unattended, but may be refused shell commands.
