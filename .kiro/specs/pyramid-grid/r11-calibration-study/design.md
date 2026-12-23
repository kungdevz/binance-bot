# R11 – Calibration study: design

Section R11 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## PLAN.md (written and committed before any result is read)
- Settings: W ∈ {80, 168, 336, 720} h × k ∈ {1.6, 2.0, 2.5} × K ∈ {0, 0.2} = 24 per coin; other parameters at R11.2 defaults.
- Coins: BTCUSDT, ETHUSDT, BNBUSDT; one winner for all three (settings ranked on the mean rubric score across coins).
- Rubric and auto-rejects from R9; the winner is the top score not rejected.
- Crash set 2022-05 → 2022-12: reported for every setting (survival test), not used for ranking.
- Pass rule for the winner on calibration: beats hold X on stitched OOS return and on equity MDD for at least 2 of 3 coins.

## Run checks
0 errors, |cashflow_gap| ≤ 0.01 USDT, no warm-up bars scored, run count = settings × coins × windows.

## Review
`grid-reviewer` checks PLAN.md, the run checks and the report before the results are summarized.
