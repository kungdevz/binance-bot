# R12 – Hold-out and documentation: design

Section R12 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Hold-out run
- Only if R11 gives a go. Write and commit `reports/pyramid-holdout-2017-2021/PLAN.md` (winner settings and config hash, benchmarks, pass rule copied from R11 PLAN).
- Run once with `pyramid_report holdout`: winner + hold X + buy-and-hold on 2017–2021 per coin; then the 1.5× cost stress.
- The current engine (`liquidate`; `liquidate + gate:buy + tp2`) runs on the part with perp data, 2019-09-08 → 2021-11-22; all strategies are also reported on that sub-period so the comparison is like for like.

## Documentation
- `docs/BACKTEST_RESULTS.md`: new section with charts from `results_charts` (equity vs hold X, weekly cash-flow distribution, lock timeline, drawdown), calibration and hold-out tables, pass or fail against the manual's targets (profit factor ≥ 1.8, Sharpe ≥ 1.5).
- `reports/README.md`, `CHANGELOG.md`, steering, this spec's tasks.

## Close-out
`grid-reviewer` review of code and reports; full test suite green; commit and push to `feat/dynamodb-phase1-fixes`.


## Amendment 2026-12-24: manual alignment (user decision)
- The hold-out is the final 20% (2025-12-22 → 2026-12-22), run once per GO coin with its Tier-1 config hash through the R10 guard. Coins that are NO-GO are not run.
