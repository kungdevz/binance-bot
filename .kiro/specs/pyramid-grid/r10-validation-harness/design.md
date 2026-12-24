# R10 – Validation harness: design

Section R10 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Walk-forward windows (calibration data 2021-11-22 → 2026-12-22, UTC calendar months)
- Train window i: [start_i, start_i + 6 months). OOS window i: [start_i + 6 months + 7 days, start_i + 8 months). start_{i+1} = start_i + 2 months. Train windows overlap (rolling); OOS windows do not.
- The 7-day embargo separates train scoring from OOS scoring. Each run (train or OOS) starts with fresh capital and uses the 100 days before its first scored bar as warm-up. Warm-up bars may lie inside an earlier train window: indicators only look back and no trade or score is carried over, so this is not leakage. Warm-up bars are never scored.
- Fixed-setting evaluation: every setting (24 base + their W ± 15% variants, R11) runs on every train and OOS window. Stitched OOS = chained OOS window returns.
- Per setting report: per-window OOS returns (mean, worst, share positive) and the stitched OOS metrics.
- WFE = annualized stitched OOS return / annualized stitched train return (%); n/a if the train return ≤ 0.
- The stitched OOS is the **selection set**: picking the best of 24 on it is biased upward. Its numbers are reported as "calibration", never as an estimate of live performance. The unbiased test is the R12 hold-out.
- Adaptive variant (reported, not used for the winner): best rubric setting on each train window, run on the next OOS window.

## Stress modes (winner)
W ± 15% (also run for all settings, for the rubric), 1.5× fees and slippage, adverse fill path. Manual §8.3 pass test at 1.5× costs: profit factor > 1.5 and positive mean weekly net cash flow.

## Hold-out guard
- `pyramid_report holdout --plan reports/<name>/PLAN.md` refuses to run if the file is not tracked by git or has uncommitted changes, or if the config hash in the plan differs from the config passed to the run.
- On success it writes `reports/<name>/.holdout_ran` (timestamp, commit, config hash). A second run needs `--force --reason "..."`; the reason is appended to that file and shown in the report.


## Amendment 2026-12-24: manual alignment (user decision)
- Two tiers (manual §8.1): Tier 1 splits the calibration span 60 / 20 / 20 by time (7-day embargo between parts): in-sample calibrates (k, c, K, θ_lock) per coin and per W, validation picks W per coin, the final 20% is the hold-out. Tier 2 is the walk-forward on the first 80% (21 windows).
- Walk-forward selection: on each train window and coin the best rubric setting (auto-rejects incl. DDR > 3.5) is run on the next OOS window; if none passes or its train return ≤ 0, that OOS window stays flat in USDT.
- Hard gates per coin (math spec Category 8): stitched OOS auto-rejects (equity MDD ≤ 30%, DDR ≤ 3.5 when defined, PF ≥ 1.5, fee drag ≤ 30%); WFE = annualized stitched OOS return / annualized stitched IS return (chained train returns of the picks) ≥ 50%, n/a = fail; stability |Sharpe(W ± 15%) − Sharpe(W)| / |Sharpe(W)| ≤ 0.15 on both sides of the stitched OOS; regime coverage of the OOS weeks ≥ 40% sideways (mean ADX_4h < 25), ≥ 20% bull, ≥ 20% bear (ADX ≥ 25, mean +DI vs −DI); 1.5× cost stress of the Tier-1 config on validation (PF > 1.5, positive weekly cash flow).
