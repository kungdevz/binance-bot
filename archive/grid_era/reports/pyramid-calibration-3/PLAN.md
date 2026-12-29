# Pyramid grid calibration study 3 (manual-aligned): PLAN (signed off by the user, 2026-12-24)

Sources: `docs/CEX_Crypto_Weekly_Grid_Complete_Manual_EN.md` (final, `536c9dc`) and `docs/CEX_Grid_Mathematical_Specification_EN.md` (`48f48db`). Spec amendments: `.kiro/specs/pyramid-grid/r02, r08, r10, r11, r12`. Committed before any result of this study is read.

## Instruments and data
Spot /USDT pairs only: BTCUSDT, ETHUSDT, BNBUSDT (`data/<SYM>_1h_pyr_calib.csv`), with their USDⓈ-M perps for the hedge (`data/<SYM>_PERP_1h_1857d.csv`, funding `data/<SYM>_FUNDING_1857d.csv`, from 2021-11-22 05:00). No cross pairs.

## Strategy (fixed)
- X 0.5 of the operating spot capital; 15% of C_total is the futures margin reserve; the rest (85%) is spot capital. Cash-Flow Wallet never reinvested, never used as margin.
- S0 base build only while −2.2 ≤ D_ATR ≤ 0 and no strong bear trend (θ_lock).
- STATE 4 below D: hedge only (no sub-grid); the main grid freezes. Short 50% of the coin held at the next perp open, 2× isolated, taker 0.05% + half spread, 8 h funding, liquidation at 0.4% maintenance. Each closed hedge (PnL + funding − fees) counts as a trade.
  - Open: at a close with close ≤ D and −DI_4h > +DI_4h (checked every close while frozen and below D, one short at a time).
  - (i) New-base close: close ≤ D × (1 − M) and trend exhaustion (ATR_4h ≤ 1.15 × SMA50(ATR_4h) and (ADX_4h < θ_unlock or ADX falling 2 bars)) → close the short and reset the grid at the new VWAP if −2.2 ≤ D_ATR ≤ 0; otherwise stay flat (no short, no grid) until D_ATR enters [−2.2, 0], then reset. Applies also when no short was open.
  - (ii) Reclaim stop: close ≥ D × (1 + M) before a new base → close the short and resume the grid (recenter as before).
- Fees: spot maker / taker 0.1%; δ 0.03%; 3-term slippage (α 0.10, η 0.20, base-coin 1m volume); fee floor 0.8%. No trend exit (not in the manual).

## Calibrated settings (216 per coin)
W {80, 168, 336, 720} × k {1.6, 2.0, 2.5} × K {0, 0.2} × c {0.5, 0.65, 0.8} × θ_lock {22, 25, 28}, θ_unlock = θ_lock − 3.

## Data split (manual §8.1, math spec 8.1)
- Tier 1, 60 / 20 / 20 by time of 2021-11-22 → 2026-12-22, 7-day embargo, fresh 1,000 USDT and 100-day warm-up per part:
  in-sample 2021-11-22 → 2024-12-09 (calibrates k, c, K, θ_lock per coin and per W); validation 2024-12-16 → 2025-12-15 (picks W per coin); **hold-out 2025-12-22 → 2026-12-22** (single shot, R12, not run by this study).
- Tier 2, walk-forward on 2021-11-22 → 2025-12-15: 21 windows (6-month train → 7-day embargo → 2-month OOS, step 2 months). On each train window and coin the best rubric setting is picked; if every setting is auto-rejected or the best train return ≤ 0, the next OOS window stays flat in USDT.

## Ranking and hard gates (per coin; math spec Category 8 "never report-only")
Rubric 35 / 30 / 20 / 15 with auto-rejects equity MDD > 30%, DDR > 3.5 (when defined), PF < 1.5, fee drag > 30%. A coin is **GO** only if all hold:
1. Tier 1 yields a config (in-sample and validation pass the auto-rejects).
2. Stitched walk-forward OOS passes the auto-rejects.
3. WFE = annualized stitched OOS return / annualized stitched IS return (chained train returns of the picks) ≥ 50%; n/a fails.
4. Stability: |Sharpe(W ± 15%) − Sharpe(W)| / |Sharpe(W)| ≤ 0.15 on both sides of the stitched OOS.
5. Regime coverage of the OOS weeks ≥ 40% sideways, ≥ 20% bull, ≥ 20% bear (pre-check: BTC 44/30/27, ETH 47/25/28, BNB 50/26/23: pass).
6. 1.5× fees and slippage on the Tier-1 config over validation: PF > 1.5 and positive mean weekly cash flow.
GO coins run the hold-out once with their Tier-1 config hash (R10 guard). NO-GO coins are not run. Hold X (X 0.5) is reported next to every result, not a gate.

## Run checks
0 errors, max |cashflow_gap| ≤ 0.01 USDT (spot + futures wallet), no warm-up bar scored, run count = expected (14,256 stage-1 runs + validation, OOS and stress runs).

## Disclosure (selection history and what was seen)
- Study 1 (24 settings, NO-GO), diagnostics (18 variants), pre-checks (24 variants) and the study-2 PLAN ran on the same calibration data. Study 2 finished and is superseded unread; the agent saw only the last log lines (a few PF auto-rejects).
- **The new hold-out period (2025-12-22 → 2026-12-22) is not untouched** (user decision: keep it as the hedged evaluation hold-out with this disclosure; post-2026-12 live / paper data is the clean forward test). Study 1 OOS windows reached 2026-11-22, the diagnostics located the deepest drawdowns in 2025-08 → 2026-11, and a smoke run of the hedge mode on the full span (default settings) was seen. The design changes (hedge, entry zone) were motivated partly by those drawdowns. A hold-out result on this period is therefore biased. Two smoke runs of the hedge mode on the full span (default settings) were seen: with the old close rule the hedges lost on all three coins; with the two-way close rule BTC +69, ETH +149, BNB −66 USDT hedge PnL before funding and fees.
- The numbers in `reports/pyramid-calibration/diagnostics.md` and `precheck.md` were not reviewed by `grid-reviewer`.

## Decisions (user, 2026-12-24)
a. Hedge orders at the next bar's perp open, taker fee + half spread: confirmed.
b. Hedge close: two-way rule above (new-base take-profit and grid reset / reclaim stop): user rule.
c. Hedge PnL and funding in the futures wallet, counted as trades; Cash-Flow Wallet never touched: confirmed.
d. DDR > 3.5 is an auto-reject; DDR is undefined (no reject) when balance MDD < 1% of capital, so zero realized loss is never an infinite DDR: confirmed.
e. GO per coin; regime gate as minimums ≥ 40 / 20 / 20: confirmed.
f. X 0.5 of the 85% spot capital (15% perp margin reserve); the non-manual VWAP trend exit is dropped: confirmed.
g. Hold-out: 2025-12-22 → 2026-12-22, run once per GO coin, labeled "seen period"; the clean forward test is post-2026-12 live / paper data.

## Command
`uv run --offline --no-project --python 3.12 --with pandas --with numpy python -m grid_bot.tools.pyramid_study3 --name pyramid-calibration-3 --workers 4` (~15 min; log `/tmp/pyr_calib3.log`).
