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
