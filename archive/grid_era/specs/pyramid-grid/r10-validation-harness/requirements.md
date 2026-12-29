# R10 – Validation harness: requirements

Section R10 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. The walk-forward SHALL use a 6-month train → 2-month out-of-sample window, stepped every 2 months.
2. Each window SHALL have a 100-day warm-up and a 7-day embargo with a portfolio reset. Walk-forward efficiency SHALL be reported.
3. Stress tests: VWAP window W ± 15% (run for every setting, needed by the rubric), 1.5× fees and slippage with the manual's pass test (profit factor > 1.5, positive weekly net cash flow), and the adverse fill path.
5. The stitched out-of-sample result SHALL be labeled a selection set, with per-window results reported; it is not an estimate of live performance.
4. The hold-out mode SHALL refuse to run without a committed `PLAN.md` whose config hash matches the run, and SHALL refuse a second run unless forced with a logged reason.


## Amendment 2026-12-24: manual alignment (user decision)
6. Validation SHALL use the manual's two tiers: a 60 / 20 / 20 time split (the final 20% is the single-shot hold-out) and the walk-forward on the first 80%.
7. WFE ≥ 50%, Sharpe stability within ±15% at W ± 15%, OOS regime coverage ≥ 40% sideways / 20% bull / 20% bear, the auto-rejects and the 1.5× cost test SHALL be hard go / no-go gates per coin.
