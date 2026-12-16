# Patterns

Working, tested code for application screens. Every block with a `// src/...` path comment on its
first line compiles under strict TypeScript, renders in a browser, and passes `scripts/uicheck.mjs`
(contrast, clipping, focus, and the arithmetic) in both themes in this skill's own test.

| Pattern | File | Reach for it when |
|---|---|---|
| Tokens and primitives (card, label, number, chip, button), light and dark, scoped to the app's root | `tokens.md` | Always, first |
| Data that adds up: a seeded generator, computed totals, shares that sum to 100, formatting | `data.md` | Any screen with numbers on it |
| Charts in plain SVG: area with comparison and tooltip, donut, bar list, sparkline | `charts.md` | Trends, splits, rankings |
| Tables: semantic, sortable, aligned numbers, narrow-screen columns | `tables.md` | Lists of records |
| The app shell: sidebar, rail, bottom bar, from container queries | `shell.md` | The frame every screen sits in |
| States and motion: skeletons, empty, error, sample data, count-ups | `states.md` | Loading, nothing, failure, and the first view |
| A worked screen: revenue overview | `screen.md` | Seeing all of it work together |

## Building a new screen

1. **Name what the screen answers** in one question: "How is revenue doing this quarter?"
2. **Generate the data first** (`data.md`) and derive every figure from it.
3. **Lay out the answer first, the detail after:** headline figures, then the trend, then the split,
   then the records.
4. **Build on the tokens and primitives** (`tokens.md`); charts from `charts.md`, records in a
   `DataTable`.
5. **Design the other states** (`states.md`).
6. **Mark the arithmetic** (`data-total-of`, `data-part-of`, `data-share-of`) and run
   `scripts/uicheck.mjs`.
