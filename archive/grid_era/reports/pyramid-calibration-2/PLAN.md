# Pyramid grid calibration study 2: PLAN (approved by the user, 2026-12-24)

Follows `reports/pyramid-calibration/` (R11, NO-GO: all 24 settings auto-rejected, equity MDD 40–71% vs a 30% limit). This plan is committed before any result of this study is read. The R12 hold-out is untouched and stays untouched unless this study ends GO.

## Approval and goal
The user approved decisions (a)–(e) at the end of this file. Goal: **cash flow in USDT**, not accumulating coin; scope `all` (sell lots and base, return fully to USDT in a downtrend) is the preferred variant and is tested next to scope `grid`. The report adds the user's cash-flow views (weekly net cash flow in USDT, share of time fully in USDT) next to the rubric; the winner is still chosen by the rubric above. THB is not modelled (no THB price data): any THB figure would be a conversion of the USDT result at a rate chosen by the reader.

## Instruments
Only spot **/USDT pairs**: BTCUSDT, ETHUSDT, BNBUSDT (files `data/<SYM>_1h_pyr_calib.csv`, symbol filters in `grid_math.FILTERS`). No cross-coin pairs (BNB/BTC etc.) are used anywhere in the data, the engine or the benchmarks.

## Disclosure: what was already looked at on the calibration data (selection history)
- Study 1: 24 settings (W 80/168/336/720 × k 1.6/2.0/2.5 × K 0/0.2), 27 windows, X = 0.5. NO-GO.
- Diagnostics (`diagnostics.md`): 2 reference settings (W720_k2.5_K0.2, W168_k2.0_K0.2) × 9 variants (X 0.5/0.3/0.2/0.1/0, trend exit grid/all at X 0.5 and 0.3, trigger = buy lock).
- Pre-checks (`precheck.md`): the same 2 settings × 12 variants (trigger lock / ADX-fast / VWAP break × scope grid / all × X 0.5 / 0.3) and the drawdown timing by state.
- Total: about 24 + 18 + 24 = 66 configurations evaluated on the same calibration windows before this plan. The numbers in `diagnostics.md` and `precheck.md` have **not been reviewed** by `grid-reviewer` (the review answer of 2026-12-24 was cut off); treat them as unreviewed.
- Consequence: anything chosen here is more selected than a single study. The only unbiased test is the hold-out.

## What the pre-checks showed (unreviewed, 2 of 24 settings)
1. BNB's deepest drawdown is the 2022-11 FTX shock: price fell before any lock fired; the buy lock came 26 hours after the peak and about 60% of the loss was already taken. A faster trigger is needed, not a lower X.
2. Trigger comparison at X = 0.3: the VWAP break (D_ATR < −1) kept equity MDD under 30% on 3 of 3 coins for W168 (scope `grid` 22/27/29%, scope `all` 19/21/24%) and on 2 of 3 for W720; the buy lock and the ADX-fast trigger reached 2 of 3 at best. BNB passes only with the VWAP trigger.
3. DDR: of 72 setting-coin pairs, 72 fail equity MDD and 70 fail DDR, none fail DDR alone; DDR correlates weakly with equity MDD (Spearman 0.19). Exit runs show median DDR 1.3 and median balance MDD 25.6% (calibrated: DDR 7.1, balance MDD 7.1%), and 35 of 72 exit runs pass DDR < 3.5 while failing equity MDD < 30%. DDR rewards realizing losses and adds no rejection power here.

## Design changes versus study 1 (the only ones)
1. **Trend exit** (already in the code, opt-in, default off): when `D_ATR < −1` at a 1h close, sell the grid lots (scope `grid`) or lots and base (scope `all`) at that close with taker fee and bulk slippage; stay flat; re-enter when `D_ATR ≥ −1` and the state is not S2. Re-entry rebuilds the base through S0 and recenters the grid. Threshold 1.0 is fixed, not tuned.
2. **X fixed at 0.3** (the study-1 default 0.5 failed the drawdown limit by itself: hold X 0.5 draws down 32–41%). The comparator is hold X at 0.3 on the same windows.
3. **DDR is no longer an auto-reject** (reported only). Auto-rejects: equity MDD > 30%, profit factor < 1.5, fee drag > 30%, on any coin. In the rubric the safety half that used DDR becomes the min-max score of (−equity MDD). Other rubric parts unchanged. (Code: `score_settings(..., use_ddr=False)`.)

## Tuned settings
W ∈ {80, 168, 336, 720} × k ∈ {1.6, 2.0, 2.5} × K ∈ {0, 0.2} (24) × exit scope ∈ {grid, all} = 48 settings per coin, each also at W × 0.85 / × 1.15 for stability. Fixed: c 0.65, ADX lock 25 / unlock 22, shock 2.5, fee floor 0.8%, δ 0.03%, X 0.3, S0 tranche 10%, S0 timeout 336 bars, exit trigger D_ATR < −1, maker and taker fee 0.1%.

## Data, windows, ranking
Same as study 1: calibration files scored from 2021-11-22, 27 walk-forward windows (6-month train, 7-day embargo, 2-month OOS, step 2 months), fresh 1,000 USDT and 100-day warm-up per run. Rubric on the stitched OOS result averaged over BTC, ETH, BNB; winner = highest score not rejected. Crash set 2022-05-01 → 2022-12-31 reported for every setting (not used for ranking). Asset screening reported.

## Pass rule and go / no-go (decided now)
GO requires all of:
1. A winner exists (equity MDD < 30% on all 3 coins on the stitched OOS result).
2. The winner beats hold X (X = 0.3, same windows) on stitched OOS equity MDD for at least 2 of 3 coins **and** on stitched OOS return for at least 2 of 3 coins.
3. 1.5× fees and slippage on the full calibration period: profit factor > 1.5 and positive mean weekly net cash flow on at least 2 of 3 coins.
4. Selection guard: the winner's score must not depend on one window: its stitched OOS return stays positive on at least 2 of 3 coins after removing the best single OOS window of each coin.
Reported, not gating: W ± 15%, adverse path, walk-forward efficiency, per-window returns, number of exits per window, share of time exited.
GO → hold-out PLAN (R12) with the winner's config hash, run once. NO-GO → the hold-out is not run and this research line stops until the user decides; no new variant is tried on the calibration windows without a new plan.

## Run checks
0 errors, max |cashflow_gap| ≤ 0.01 USDT, no warm-up bar scored, run count = (48 × 3 configs) × 3 coins × 27 windows × 2 + 48 × 3 crash-set runs; every setting shows ≥ 1 exit across the study (otherwise the exit is not active); `trend_exit` runs show no grid lot held while exited.

## Code (committed before this PLAN)
`score_settings(use_ddr=False)`, `pyramid_calibrate --mode exit` (48 settings with scope and the fixed VWAP trigger, hold-X comparator at X 0.3, selection guard 4, "every setting exits at least once" check, cash-flow columns), tests in `tests/test_pyramid_r11_calibration.py`, `CHANGELOG.md`.

## Command
`uv run --offline --no-project --python 3.12 --with pandas --with numpy python -m grid_bot.tools.pyramid_calibrate --mode exit --name pyramid-calibration-2 --workers 4` (about 8–10 minutes; log `/tmp/pyr_calib2.log`).

## Not done here
Current engine rerun (needs DynamoDB and perp data). The stitched OOS numbers are a selection set, not a live estimate. `grid-reviewer` reviews this PLAN and the run checks before results are summarized.

## Decisions (all approved by the user)
(a) X fixed at 0.3. (b) VWAP-break trigger at D_ATR < −1, scope grid and all both tested. (c) DDR dropped as an auto-reject. (d) Re-using the same calibration windows a second time (66 configurations seen). (e) Selection guard 4 and "all 3 coins must pass equity MDD < 30%".
