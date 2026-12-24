# R11 – Calibration study: design

Section R11 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## PLAN.md (written and committed before any result is read)
- Settings: W ∈ {80, 168, 336, 720} h × k ∈ {1.6, 2.0, 2.5} × K ∈ {0, 0.2} = 24 per coin; other parameters at R11.2 defaults.
- Coins: BTCUSDT, ETHUSDT, BNBUSDT; one winner for all three (settings ranked on the mean rubric score across coins).
- Rubric and auto-rejects from R9; the winner is the top score not rejected.
- Crash set 2022-05 → 2022-12: reported for every setting (survival test), not used for ranking.
- Pass rule for the winner on calibration: beats hold X on stitched OOS return and on equity MDD for at least 2 of 3 coins.

- Stability runs: each of the 24 settings also runs at W × 0.85 and W × 1.15 (rounded to whole hours): 72 configs × 3 coins × (train + OOS) per window.
- Manual §8.3 cost stress on the winner (1.5×): profit factor > 1.5 and positive mean weekly net cash flow; reported, and part of the pass rule.
- Asset screening (R9.4) reported per coin.

## Go / no-go for the hold-out
- If every setting is auto-rejected, or the winner fails the pass rule or the cost stress, the hold-out is **not** run. The report says so; the hold-out stays unused for a revised design.
- Otherwise the winner's config hash goes into the hold-out PLAN.md (R12).

## Run checks
0 errors, |cashflow_gap| ≤ 0.01 USDT, no warm-up bars scored, run count = 72 configs × 3 coins × windows × 2 (train, OOS), plus the crash-set and stress runs.

## Review
`grid-reviewer` checks PLAN.md, the run checks and the report before the results are summarized.


## Amendment 2026-12-24: manual alignment (user decision)
- Study 3 replaces studies 1–2 (study 2 superseded, unread): 216 settings per coin = W {80,168,336,720} × k {1.6,2.0,2.5} × K {0,0.2} × c {0.5,0.65,0.8} × θ_lock {22,25,28} (θ_unlock = θ_lock − 3); X 0.5; hedge mode; no trend exit (not in the manual). Per-coin selection. GO is decided per coin. Tool: `python -m grid_bot.tools.pyramid_study3`.
