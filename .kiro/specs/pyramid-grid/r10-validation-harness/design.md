# R10 – Validation harness: design

Section R10 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Walk-forward windows (calibration data 2021-11-22 → 2026-12-22)
- Train 6 months → embargo 7 days → out-of-sample 2 months; step 2 months.
- Each window run starts fresh (capital reset) with 100 days of warm-up bars for indicators; warm-up bars are never scored.
- Fixed-setting evaluation: every setting runs on every train and out-of-sample window. Stitched OOS = chained window returns.
- WFE = annualized stitched OOS return / annualized stitched train return (reported as % ; n/a if the train return ≤ 0).
- Adaptive variant (reported, not used for the winner): pick the best rubric setting on each train window and run it on the next OOS window.

## Stress modes (winner only)
- W ± 15% (rounded to whole hours), 1.5× fees and slippage, adverse fill path. Each reported next to the base result.

## Hold-out guard
- `pyramid_report holdout --plan reports/<name>/PLAN.md` refuses to run if the file is not tracked by git or has uncommitted changes.
- On success it writes `reports/<name>/.holdout_ran` (timestamp, commit). A second run needs `--force --reason "..."`, and the reason is appended to that file.
