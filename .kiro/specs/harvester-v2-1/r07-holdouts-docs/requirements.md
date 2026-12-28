# R7 – Hold-outs and documentation: requirements

Section R7 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. Only a tier with an eligible calibration winner SHALL run its hold-outs, once, with the frozen config hashes, through the PLAN guard; per-coin outcomes GO / CONDITIONAL GO / NO-GO as in v2.
2. `docs/BACKTEST_RESULTS.md`, `reports/README.md`, steering, `CHANGELOG.md` and spec tasks SHALL record v2.1 (and v2.0's NO-GO).
3. `grid-reviewer` SHALL review PLAN, code and results; tests green; commit (push is the user's decision).

## Outcome (2026-12-25)
R6 found no eligible candidate in either tier, so requirement 1 does not apply: no hold-out PLAN is written and no hold-out file is loaded or run. The user closed v2.1 as NO-GO (2026-12-25) and limited R7 to documentation. Requirement 3 (grid-reviewer review) was not run; it is listed as not done.
