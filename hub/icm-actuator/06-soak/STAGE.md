# Stage 06: Zero-False-Positive Soak Bench

## In
- All 81+ registered cartridges in `cartridges/`.
- Warm `llama-server` cascade models in `models/`.

## Do
- Build `icm_actuator/soak.py` with strict 5-gate zero-false-positive verification.
- Add `cartridges/soak_bench.json` so the actuator runs its own soak tests.
- Measure real CPU, peak RSS RAM, throughput, and per-tool pass rates.
- Accumulate every run to `data/benchmarks/soak_*.jsonl`.

## Out
- Strict soak runner rejecting mocks, placeholder args, and silent failures.
- Accumulated benchmark JSONL data and utilization telemetry report.

## Check
- Unit tests verify every false-positive trap is strictly rejected.
- Write `06-soak/output/check.md` starting with `Status: pass`.
