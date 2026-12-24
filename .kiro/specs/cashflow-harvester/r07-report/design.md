# R7 – Benchmarks and report tool: design

Section R7 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Implementation (R7, 2026-12-24)
`grid_bot/strategy/harvester/report.py`: `bench_curves`, `curve_summary`, `run_coin` (assess + benchmarks + run checks + JSON-friendly record with `_curves`), `portfolio` (equal weight over the common scored window, each coin rebased to its own capital at the window start; yield = Σ inflows / (N × capital) / years), `to_markdown`, `to_json`. `grid_bot/tools/harvester_report.py`: `run` (one config per coin) and `sweep` (the 6 candidates of the tier, ranked with the R6 rule). Benchmarks never enter a verdict (tested).

## Report contents per coin
Gate table (pass/fail and value), equity and wallet curves (values, no charts in this spec), monthly inflow table, benchmarks, counters (cycles, sell-outs, WAIT time, below-floor hours, gap losses), run checks (gap ≤ 0.01 USDT, errors 0).
