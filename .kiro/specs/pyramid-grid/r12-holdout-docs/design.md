# R12 – Hold-out and documentation: design

Section R12 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Hold-out run
- Write and commit `reports/pyramid-holdout-2017-2021/PLAN.md` (winner settings, benchmarks, pass rule copied from R11 PLAN).
- Run once with `pyramid_report holdout`: winner + hold X + buy-and-hold on 2017–2021 per coin; then the 1.5× cost stress.
- The current engine is not run on 2017–2021 (perp data starts 2019-09; its hedge needs it).

## Documentation
- `docs/BACKTEST_RESULTS.md`: new section with charts from `results_charts` (equity vs hold X, weekly cash-flow distribution, lock timeline, drawdown), calibration and hold-out tables, pass or fail against the manual's targets (profit factor ≥ 1.8, Sharpe ≥ 1.5).
- `reports/README.md`, `CHANGELOG.md`, steering, this spec's tasks.

## Close-out
`grid-reviewer` review of code and reports; full test suite green; commit and push to `feat/dynamodb-phase1-fixes`.
