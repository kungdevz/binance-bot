# Backtest Results: Binance TH Pure Trend-Following

Active results file. Section numbering restarts here: each trend study is one section. The earlier Grid Trading studies (sections 1-14, closed, NO-GO) are summarized below and kept in full in [archive/grid_era/docs/GRID_BACKTEST_RESULTS.md](../archive/grid_era/docs/GRID_BACKTEST_RESULTS.md). Their code, specs, tests and report folders are under rchive/grid_era/; exact original paths exist at git tag rchive/grid-era-final.

## Executive Summary of Archived Grid Studies (grid-era sections 1-14)

| Grid-era section | Strategy | Result | One-line reason | Details |
|---|---|---|---|---|
| 1-10 | Current engine: ATR lower-only spot grid + short-futures hedge (v1, v1 no-hedge) | No variant profitable on average | 177 non-overlapping 30-day blocks: every variant has a negative mean; continuous 5-year runs lose 19-37% | [archive](../archive/grid_era/docs/GRID_BACKTEST_RESULTS.md) |
| 11 | Pyramid VWAP-ATR-ADX grid | NO-GO | three pre-registered studies; no coin passes the gates; stitched out-of-sample MDD 40-71% against 30% limit | [archive](../archive/grid_era/docs/GRID_BACKTEST_RESULTS.md) |
| 12 | Cash-flow Harvester v2.0 / v2.1 | NO-GO | v2.1 halved BTC drawdown (34% to 17%) but earned 2.9-3.5%/yr against a 5% gate | [archive](../archive/grid_era/docs/GRID_BACKTEST_RESULTS.md) |
| 13 | Barbell portfolio (Pyramid 40% + Harvester 60%) | NO-GO | yield 2.1-3.4%/yr vs 6%, MDD 31% vs 25%, minimum operating ratio 0.674 vs 0.75 | [archive](../archive/grid_era/docs/GRID_BACKTEST_RESULTS.md) |
| 14 | Regime-Adaptive Concentrated LIFO v3.0 (one-shot hold-outs, 68 runs) | NO-GO | 0 of 3 cohorts GO; integrity gate failed in 13 of 14 decisive coin rows; pod made 0 trades | [archive](../archive/grid_era/docs/GRID_BACKTEST_RESULTS.md) |

Common finding: grids earn small cash flows but carry negative convexity; no grid line passed its hard gates on clean data.

# Active Pure Trend-Following Studies (Binance TH)

Next study: section 2 = 	rend_v2 (not started; needs its own spec and a PLAN committed before any run).
## 1. Pure Trend-Following `trend_v1` (Binance TH, `r_earn = 0.0`): one-shot study (closed, NO-GO)
Plan and results: `reports/trend-v1-study/` (`PLAN.md`, `runs.json`, `results.json`, `SUMMARY.md`, `results_attempt1.json`, `.study_ran`), run-set hash `34686a63a890c4ab2966b7c585955ace616b124b279d25c0057de503d995489f`, PLAN commit `bae42f0`. Spec: `docs/TREND_FOLLOWING_V1_SPEC.md`, `.kiro/specs/trend-following-v1/`. Code: `grid_bot/strategy/trend_v1/`, `grid_bot/tools/trend_v1_report.py`, shared helpers in `grid_bot/core/` (promoted from the archived packages in v2.0 with identical numbers; the 20 config hashes and spot filters were re-checked and match).

Strategy: long-only spot. Entry at the next 00:00 UTC open when the daily close is above the prior 20-day high and SMA120 and ER14 > 0.30. Size risks 1% of operating equity at a 3 ATR14 initial stop, capped by `w_max` (0.95 single, 0.25 per coin in a shared-cash portfolio). The stop only ratchets up: max(stop, peak − 3 ATR14, prior 10-day low), checked hourly with gap and intra-bar fills. No Earn (Binance TH, Thai SEC rules), taker fee 0.10% VAT-inclusive, slippage 2 bps per side; stress 1.5x both. Two-vault ledger: a trade with net profit ≥ 3R sweeps min(50%, E_op − C_0) to the cash-flow wallet. 20 runs, 0 errors, zero parameter sweeps.

### 1.1 Verdict
| Item | Span (scored) | CAGR 1.0x / 1.5x | MDD 1.0x | Calmar | PF 1.0x / 1.5x | I_op min / end | Trades | B&H CAGR / MDD | Gates failed |
|---|---|---|---|---|---|---|---|---|---|
| P1 (decisive): BTC+ETH+BNB, 30,000 | 2018-03-10 → 2021-11-21 | 13.3% / 13.1% | 6.6% | 2.01 | 4.55 / 4.47 | 0.955 / 1.404 | 62 | 144.6% / 76.5% | G3 (CAGR) |
| P2 (decisive): BTC+ETH+BNB+SOL, 40,000 | 2021-12-13 → 2026-12-21 | 4.2% / 4.0% | 7.5% | 0.56 | 1.83 / 1.78 | 0.956 / 1.179 | 87 | −9.9% / 74.7% | G3, G4 (Calmar) |
| P3 (info): 4 coins, forward year | 2025-12-22 → 2026-12-21 | 2.5% / 2.4% | 5.2% | 0.49 | 1.72 / 1.67 | 0.983 / 1.025 | 11 | −50.5% / 59.9% | G3, G4 |
| Line | P1 and P2 pass all 5 gates | | | | | | | | **NO-GO** |

Single coin (info, 1.0x): 2018–2021 CAGR BTC 3.7%, ETH 2.9%, BNB 5.7% (MDD 2.7–4.7%, PF 3.5–4.3); 2021–2026 BTC 2.0%, ETH 0.6%, BNB 0.9%, SOL 0.7% (MDD 3.1–4.8%, PF 1.46–3.47). Every single-coin item fails G3; all except S1 BTC and S1 BNB also fail G4.

### 1.2 What the numbers say
- Risk control worked: MDD 2.7–7.6% in every run against buy-and-hold MDD 59.9–95.9%; I_op never below 0.955; 0 trades before `score_from`; book gap ≤ 5.1e-11 and coin gap ≤ 1.1e-13 (limit 1e-9).
- Returns are far below the 15% gate. The 1% risk unit at a 3 ATR stop sizes each position at a few percent of equity, so time in market is 17–39% and exposure while in the market is small. P1 earns 13.3%/yr in the 2018–2021 bull cycle; buy-and-hold earned 144.6%/yr there.
- 2021–2026 is weak: P2 PF 1.83, avg win 1.36R vs avg loss −0.49R, 40% wins. It beats buy-and-hold (−9.9%/yr) on return and drawdown, but not the gates.
- Costs matter little at this trade frequency: 1.5x costs cut P1 CAGR by 0.2 pp and P2 by 0.2 pp.
- The wallet grows only through +3R sweeps (no Earn): P1 5,479 USDT, P2 1,968 USDT at the end.

### 1.3 Run disclosure
- Attempt 1 (PLAN `42c57c5`, run-set hash `1a76afd7…`) failed on a tool bug: `score_from` was computed as the first complete day + 120 calendar days, so the pre-run check refused 18 of 20 runs. The fix (`212952a`) implements the approved rule (00:00 UTC after the 120th complete day). Attempt-1 results are kept unread in `results_attempt1.json`. Attempt 2 ran once with `--force --reason`; no strategy constant, cohort, fee or gate changed between the attempts.
- All files were loaded before in the archived `regime-v3` hold-out run, and 2021–2025 data in earlier grid studies. `trend_v1` has zero parameter sweeps, but none of its windows is unseen data.

### 1.4 Conclusion
Closed as NO-GO under the locked gates. The design is a low-drawdown, low-return trend filter, not a 15%/yr strategy. No re-tuning on these spans: any change to the risk unit, stop width or `w_max` would be a new, separately pre-registered line and these spans are spent for it.

## 2. Dual Momentum Rotation + Volatility Target `trend_v2` (Binance TH, `r_earn = 0.0`): one-shot study (closed, NO-GO)
Spec `docs/TREND_V2_DUAL_MOMENTUM_SPEC.md`; PLAN commit `bbd338e`, run-set hash `9744ddb1f9688e839672a2304e218e24b99f19e4606616f2217d72d59a8980d5`; files `reports/trend-v2-study/{PLAN.md,runs.json,results.json,SUMMARY.md,.study_ran}`. Weekly (Sunday 23:00 UTC) top-2 rotation of up to 11 USDT spot coins by `M = 0.5 Z_30d + 0.5 Z_90d`, gated by `M > 0` and `Close > SMA100`, weight `min(0.48, 0.15 / sigma_ann)`, 0.10 churn band, Chandelier stop (peak − 3 ATR14d), 20% profit sweep. Ten runs (5 cohorts x 1.0x / 1.5x), run once in the foreground, 0 errors.
### 2.1 Verdict
**NO-GO: 0/3 decisive cohorts passed.** Scored from the day after the 100th complete day of the earliest coin; flat in USDT at C_0 = 10,000 before it.
| Cohort | Span (scored) | CAGR 1.0x / 1.5x | MDD 1.0x / 1.5x | Calmar | PF 1.0x / 1.5x | I_op min / end | Cycles | B&H CAGR / MDD | Gates failed |
|---|---|---|---|---|---|---|---|---|---|
| U1 (decisive): XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI | 2021-11-23 → 2026-12-21 | −5.0% / −5.6% | 36.0% / 36.7% | −0.14 | 0.85 / 0.83 | 0.651 / 0.758 | 156 | −20.8% / 81.6% | G1, G2, G3, G4 |
| C1 (decisive): BTC, ETH, BNB 2017-2021 | 2017-11-27 → 2021-11-21 | 37.7% / 37.0% | 24.9% / 25.0% | 1.51 | 2.81 / 2.77 | 0.880 / 2.786 | 100 | 222.9% / 84.3% | G1 (MDD) |
| C2 (decisive): BTC, ETH, BNB, SOL 2021-2026 | 2021-11-23 → 2026-12-21 | 0.1% / −0.7% | 30.4% / 30.8% | 0.00 | 1.01 / 0.97 | 0.719 / 0.885 | 122 | −11.1% / 77.3% | G1, G2, G3, G4 |
| A1 (info): all 11 | 2021-11-23 → 2026-12-21 | 3.7% / 2.8% | 33.8% / 34.9% | 0.11 | 1.11 / 1.08 | 0.685 / 0.981 | 179 | −16.4% / 78.3% | G1, G2, G3, G4 |
| F1 (info): all 11, forward year | 2025-12-22 → 2026-12-21 | −1.1% / −1.9% | 18.2% / 18.3% | −0.06 | 0.97 / 0.95 | 0.915 / 0.924 | 30 | −40.5% / 55.6% | G2, G3, G4 |
| Line | U1, C1 and C2 pass all 5 gates | | | | | | | | **NO-GO (0/3)** |
### 2.2 What the numbers say
- Integrity: 10 runs, 0 errors; book gap at most 3.0e-10 and coin gap at most 1.0e-11 (limit 1e-9); 0 fills before `score_from` in every run; 0 duplicate rows; 0 skipped orders.
- C1 (2017-2021 bull and the 2018 bear) is the only cohort with a real edge: CAGR 37.7%, Calmar 1.51, PF 2.81, `I_op` min 0.880. It fails G1 only: MDD 24.9% against the 20% limit (25.0% against 22% at 1.5x). Buy-and-hold made 222.9%/yr there with an 84.3% MDD.
- On the 2021-2026 data the rotation does not earn its costs: U1 loses 5.0%/yr with a 36.0% MDD (PF 0.85), C2 is flat (0.1%/yr, MDD 30.4%), A1 earns 3.7%/yr. It beats buy-and-hold on return in every 2021-2026 cohort (B&H −11% to −21%/yr) but not on the gates. Drawdown is 30-37%, above the 20% limit, even though the position is at most 0.96 of equity.
- Exits: stops dominate (U1 108 of 156 cycles, C2 75 of 122, A1 103 of 179, C1 70 of 100 are stop-outs; 1 U1 exit was a gap stop). Win rates are low in 2021-2026 (U1 56 of 156 cycles net positive, C2 41 of 122).
- U1 is the only untouched cohort for trend following and it fails every gate except conservation. Net PnL by coin in U1 is positive only for XRP (+790) and SUI (+654).
- Costs matter little: 1.5x costs lower CAGR by 0.6 to 0.9 pp.
- Wallet: C1 sweeps 7,934 USDT into `W_cf`; the 2021-2026 cohorts 119 to 2,227 USDT at 1.0x.
### 2.3 Run disclosure
- Run once in the foreground (`--workers 1`) with the PLAN committed and clean; no attempt was repeated; `.study_ran` holds one `RAN` line. No constant, cohort, fee, gate or rule changed between the PLAN and the run, and none changes after reading the results.
- All files were loaded before in archived `regime_v3` runs; C1 and C2 were also loaded in `trend_v1`; U1 (7 coins) had zero prior exposure to any trend-following strategy. A1 and F1 overlap the data of U1, C2 and `trend_v1` and are informational; F1 is a forward slice by date only.
### 2.4 Conclusion
Closed as NO-GO under the locked gates. No re-tuning on these spans: a change of momentum weights, lookbacks, `K_max`, volatility target, band or stop width is a new, separately pre-registered line, and the U1 / C1 / C2 spans are spent for it.

## 3. Regime-Gated Keltner Range-Bounce `channel_v1` (Binance TH, `r_earn = 0.0`): one-shot study (closed, NO-GO after Attempt 2)

Spec `docs/TREND_CHANNEL_V1_SPEC.md` (section 0 holds the attempt history); pre-registration `.kiro/specs/channel-v1-study/`; PLAN `reports/channel-v1-study/PLAN.md` (Attempt 2). Results `reports/channel-v1-study/{results.json,SUMMARY.md,verdict.json}`; Attempt 1 archive `*_attempt1_deadlock.*` in the same folder.

### 3.1 Attempt 1 transparency note (0 trades, NO-GO)
Attempt 1 (PLAN commit `154169d`, run-set hash `9c77472a8168418ddaf6af6249de3b844488c24fa93c76e621ebdd1eda308812`) opened **0 trades in all 12 runs**, so no trade return was observed. Causes:
- Algebra. With `KC_mid - KC_lower = 2 ATR`, `x = P_entry - KC_lower > 0` and a stop one ATR below the band (`delta >= x + ATR`), the midline R:R is `(2 ATR - x) / (x + ATR) <= 2`. The 1.80 hurdle needs `x <= 0.07 ATR`. All 36 HYBRID signals (10 in P1, 26 in P2) died on `rr_below_min`.
- Data. After the run I read the daily table of BTCUSDT and SOLUSDT 2021-2026: the regime gate held on 193 of 1,835 days (BTC) and 70 (SOL); the daily low reached `KC_lower` on 2 and 0 of them; daily RSI(14) was below 35 on none.
That read happened before Attempt 2 was written. The Attempt 2 constants below were therefore chosen with knowledge of that diagnostic and are **not out-of-sample** for those two symbols. The rest of the data is not unseen either (same files as the closed `trend_v1` study).

### 3.2 Attempt 2 changes (in place, no `channel_v2`)
Regime `close <= H_20d_prev`, `ER <= 0.30`, `ADX < 28`, `W_half 0.035-0.180`; `KC_lower = EMA20 - 1.75 ATR`; `RSI < 42`; stop = sweep low - 0.50 ATR clamped to 0.80-1.50 ATR; R:R 1.40 to the 50/50 blend of TP1 and TP2; `(TP1 - P_entry)/P_entry >= 2.5%`; C3 threshold 3.5%. Gates C1, C2, C4, C5, C6, the exit controls, fee and dust rules, the 70/30 coordinator and the mutex are unchanged. PLAN `c4f156c048ea92803e8dc8adb56271efc3eff02f9a4546b3107e00d2a1e9ec50` was committed (`e4e9a16`) before any price row of Attempt 2 was read; the run used `--force --reason` once. Tests: 336 passed (279 baseline + 57 channel tests), 20 `trend_v1` hashes equal, `git diff 43ca9e1` on the protected paths empty.

### 3.3 Verdict
**NO-GO.** No mode passes C1.

| Mode | C1 | C2 | C3 | C4 | C5 | C6 |
|---|---|---|---|---|---|---|
| `1D_PURE` | FAIL | pass | pass | pass | pass | pass |
| `HYBRID_1D_4H` | FAIL | pass | FAIL | FAIL | pass | pass |

Standalone channel sleeve (1.0x; PF at 1.5x in brackets):

| Cohort | `1D_PURE` trades / PF / CAGR / MDD | `HYBRID_1D_4H` trades / PF / CAGR / MDD |
|---|---|---|
| P1 2017-2021 (3 coins) | 5 / 5.23 (5.06) / 1.7% / 2.3% | 15 / 1.08 (1.04) / 0.6% / 4.8% |
| P2 2021-2026 (4 coins) | 13 / 1.05 (1.00) / 0.1% / 4.4% | 40 / 1.63 (1.30) / 1.3% / 3.9% |
| P3 2025-12 to 2026-12 | 4 / 0.01 (0.00) / -2.8% / 2.9% | 6 / 0.33 (0.00) / -2.0% / 3.7% |

### 3.4 What the numbers say
- C1 fails in both modes. `1D_PURE` has PF 5.23 in P1 on only 5 trades (4 wins out of 5; not a statistic) and 1.05 / 1.00 in P2 against the required 1.35 / 1.20. `HYBRID_1D_4H` has PF 1.08 in P1 (needs 1.35) and 1.63 / 1.30 in P2. Exits are mostly stops (`1D_PURE` P2: 9 intrabar stops, 2 TP2, 1 time stop, 1 macro exit).
- C3 passes for `1D_PURE` (median winning return 10.0% in P1, 4.2% in P2) and fails for `HYBRID_1D_4H` (3.3% in P2).
- C4 passes for `1D_PURE` only by a negligible margin: combined Calmar 2.0116 vs 2.0115 (P1 1.0x), 1.9817 vs 1.9735, 0.5680 vs 0.5575, 0.5275 vs 0.5217. Combined CAGR is lower than `trend_v1` at full capital in every run (10.1% vs 13.3% in P1, 3.0% vs 4.2% in P2); the sleeve earned 416 USDT (P1) and 35 USDT (P2) against 12,312 and 6,381 for the 70% trend sleeve. The pass reflects the capital split, not a channel edge.
- C2 passes (standalone MDD <= 4.9%, I_op min >= 0.958) because the sleeve is rarely invested (2-9% of the time). C5: 0 overlap bars, 0 mutex blocks and 0 handoffs in all 24 combined runs, gaps <= 1e-9, 0 errors. C6 passes.
- P3 is negative in both modes (4-6 trades, PF <= 0.33).

### 3.5 Conclusion
`channel_v1` as respecified is closed. The unlock produced trades but not a tradable edge: the standalone sleeve fails the profit-factor gate with 13-40 trades in P2 and is flat after costs. A further loosening or a new regime, band or exit definition is a new line with its own PLAN and, because Attempt 2 was tuned after seeing data, should not be pitched as a fresh out-of-sample test. `trend_v1` and its paper runner are untouched.

### 3.6 Forensic audit of Attempt 2 (read-only, no parameter change)
Standalone sleeve, 1.0x, the committed Attempt 2 code re-run once for per-trade detail (83 trades, both modes, P1-P3). Average R by exit class (count / avg R):

| Class | `1D_PURE` P1 / P2 / P3 | `HYBRID_1D_4H` P1 / P2 / P3 |
|---|---|---|
| Initial stop (intrabar; no gap stops) | 1 / -1.04, 5 / -0.98, 3 / -0.95 | 7 / -1.03, 11 / -0.90, 4 / -0.76 |
| Breakeven stop after the +1 ATR ratchet | 0, 3 / +0.02, 1 / +0.02 | 1 / +0.01, 13 / +0.02, 1 / +0.02 |
| Stop after TP1 | 1 / +0.60, 1 / +0.45, 0 | 2 / +0.83, 3 / +0.59, 0 |
| TP1 + TP2 fills | 1 / +1.71, 2 / +2.08, 0 | 1 / +2.09, 4 / +1.82, 0 |
| `time_stop` | 2 / +1.65, 1 / +1.03, 0 | 3 / +1.68, 7 / +1.09, 1 / +0.97 |
| `macro_breakdown` | 0, 1 / -0.47, 0 | 1 / -0.87, 2 / -0.16, 0 |
| All | 5 / +0.91, 13 / +0.02, 4 / -0.71 | 15 / +0.05, 40 / +0.17, 6 / -0.34 |

- **Breakdown vs stop-hunt.** For every losing trade the first event within 10 days after the exit was classified as a daily close below SMA120 (breakdown) or a daily high at or above EMA20 (revert). P2 + P3: `1D_PURE` 7 of 9 losers broke down (78%), `HYBRID_1D_4H` 13 of 17 (76%). All 7 P3 losers broke down. P1 `HYBRID_1D_4H` is the exception (2 of 8 broke down, 6 reverted). Sample sizes are small (9 and 17 losers) and the unit is losing trades (stop-outs plus macro exits), not only stop-outs.
- **Implementation integrity.** All 22 signal sets (cohort x mode x symbol) match an independent plain-loop recomputation of daily and 4h bars, EMA, Wilder ATR/ADX/RSI, ER, the regime gate and the 4h-to-day level mapping. All 83 trades pass recomputation of entry price, stop distance and clamp, risk <= R_unit, notional <= w_max x E_op, base-coin fee, leg proceeds and `pi_net`, TP and stop prices against the bar, macro exit time and stop monotonicity. The worst-case stop-before-TP ordering never occurred in the real data (covered by unit tests). One P1 `HYBRID_1D_4H` time stop exited after 241 wall-clock hours because the data lacks an hour; `bars_held` counts bars (241), as specified.
- **Conclusion.** Initial stops cost about -1R as designed, breakeven stops cost fees only, and `time_stop` and TP exits are the winners. The P2 edge of `1D_PURE` is +0.02R per trade before the capital-split drag. The losses come from regimes that failed after entry, not from a defect. User decision 2026-12-30: all spot range and dip-buying research lines are closed permanently (no Double-Sweep, no `channel_v2`); portfolio capital stays with `trend_v1` (paper profiles `trend_v1_r10` / `trend_v1_r20`).
