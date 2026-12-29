# Tool first: what we are building (owner's requirement, 2026-12-23)

Read this before changing the actuator, the ICM prompt hook, the DSM or toolkit search.

## The order, on every prompt
1. **Split** the prompt into every separate ask (each sentence or list item). Nothing is dropped.
2. **Search what we already have**, immediately and locally, for each ask: built-in tools (`project-toolkit/tools/`), actuator actions, the approved library, saved answers. The result is put in front of the AI before it does anything.
3. **Search the internet** for tools that can do the asks nothing local covers. Automatic, in the background, keywords only.
4. **Store** what is found so the next prompt finds it locally. Found is not installed: installing or running downloaded code needs the owner's yes.
5. **Delegate** what no tool can do: local models on both PCs first, then other models. The paid model plans, decides and checks.

## Big prompts: the context file
- A major prompt is saved word for word to its own markdown file in the project it concerns, so nothing is lost or re-summarised.
- That file lists every ask as its own segment, and each segment is rewritten several ways (plain task, tool search, library/component search, asset search, how-to/guide search, synonyms from the field) so the search finds the best tools and assets.
- The searches run from these segments. Results, the chosen handler and progress are written back to the same file, which is the reference for the whole job.
- Everything useful found (tool, asset source, technique) is stored in the actuator's catalogue, reusable in any future project, with source and licence, marked unreviewed until the owner approves it.

## Rules
- No redundancy: if a tool or actuator action can do a piece of work, no model also does it or redoes it. A model only runs what is missing and checks results.
- Code and tools do the work before any model does.
- Every ask ends with a named handler: a tool, a model tier, or "needs the owner". No silent gaps: say what has no tool.
- A search that fails is retried, and if it still fails it is reported as failed, never as done.
- Only generic keywords leave the PC: no names, paths, emails, project names or secrets.
- The hook must never block or slow a prompt noticeably (local step under 2 s, internet step in the background), and must fail open.
- The actuator can take screenshots of a running page, including menus reached by clicking.

## Done means
Running the owner's UI-audit prompt through the hook lists: its asks, the built-in screenshot checker for the screenshot ask, a queued or finished internet search for uncovered asks, and a handler for every ask.
