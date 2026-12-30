# Stage 01: Spec and Cartridge Contract

## In
- Project goals from `CONTEXT.md` and `_shared/plan.md`.

## Do
- Define universal cartridge schema in `01-spec/schemas/cartridge.schema.json`.
- Define base action schema in `01-spec/schemas/action.schema.json`.
- Author starter cartridges in `cartridges/` for universal local workflows.

## Out
- Validated JSON schemas in `01-spec/schemas/`.
- Validated starter cartridges in `cartridges/*.json`.

## Check
- Every JSON file parses cleanly and matches required contract fields.
- Write `01-spec/output/check.md` starting with `Status: pass`.
