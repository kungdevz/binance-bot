# Pyramid grid calibration study: PLAN

Section R11 of `.kiro/specs/pyramid-grid/`. Written and committed before any result of this study is read.

## Disclosure
Earlier smoke runs (R8–R10 demos in `reports/pyr_demo/`, `pyr_wf_demo/`, `pyr_stress_demo/`) used a few default-like settings (W 168, k 1.6 / 2.0, K 0 / 0.2) on the same calibration data. They are not part of this study and did not change the design below, but they were seen.

## Data and windows
- Calibration files `data/<SYM>_1h_pyr_calib.csv` (BTCUSDT, ETHUSDT, BNBUSDT), scored from 2021-11-22 to the end of the file. The hold-out files are not touched.
- Walk-forward: train 6 months, 7-day embargo, OOS 2 months, step 2 months (calendar months, UTC). Each run starts with 1,000 USDT and a 100-day warm-up that is not scored.

## Settings (24 per coin)
W ∈ {80, 168, 336, 720} h × k ∈ {1.6, 2.0, 2.5} × K ∈ {0, 0.2} (K_buy = K_sell). Fixed at manual defaults: c 0.65, ADX lock 25 / unlock 22, shock 2.5, fee floor 0.8%, δ 0.03%, X 0.5, ATR/ADX period 14, S0 tranche 10%, S0 timeout 336 bars, locks and resets on, maker 0.1%, taker 0.1%.
Each setting also runs at W × 0.85 and W × 1.15 (whole hours) for the stability score: 72 configs × 3 coins × windows × 2 (train, OOS).

## Ranking
- Rubric of R9 on the **stitched out-of-sample** result of each setting, per coin, averaged over the 3 coins (one winner for all coins). Auto-rejects: equity MDD > 30%, DDR > 3.5 (when defined), profit factor < 1.5, fee drag > 30%, on any coin.
- Stability = 1 − |Sharpe(W ± 15%) − Sharpe(W)| / |Sharpe(W)| on the stitched OOS Sharpe, clipped to [0, 1], mean of both sides, mean over coins.
- Winner = highest total score that is not rejected. Ties: the first listed.
- The crash set 2022-05-01 → 2022-12-31 (one fresh-capital run per setting and coin) is reported, not used for ranking.

## Pass rule and go / no-go (decided now)
1. Beats hold X (X = 0.5, same OOS windows, chained like the strategy) on stitched OOS return **and** on equity MDD, for at least 2 of 3 coins.
2. 1.5× fees and slippage on the full calibration period: profit factor > 1.5 and positive mean weekly net cash flow (manual §8.3), for at least 2 of 3 coins.
3. Reported for the winner, not gating: W ± 15% and the adverse fill path on the full calibration period; asset screening; walk-forward efficiency and per-window returns.
- **GO** only if a winner exists and rules 1 and 2 pass. Otherwise **NO-GO**: the hold-out is not run and stays unused for a revised design. The result is reported either way.
- No parameter, rule or window is changed after the results are read. A revised design starts a new plan.

## Run checks
0 errors, max |cashflow_gap| ≤ 0.01 USDT, no warm-up bar scored, run count = 72 configs × 3 coins × windows × 2 + 72 crash-set runs.

## Not done here
- The current engine is not rerun on these windows (needs the local DynamoDB stack and perp data); `docs/BACKTEST_RESULTS.md` is cited as reference only.
- The stitched OOS numbers are a selection set (best of 24): biased upward, not a live estimate.

## Command
`uv run --offline --no-project --python 3.12 --with pandas --with numpy python -m grid_bot.tools.pyramid_calibrate --name pyramid-calibration --workers 4`
