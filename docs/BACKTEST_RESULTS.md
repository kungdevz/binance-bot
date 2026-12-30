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

## 3. Regime-Gated Keltner Range-Bounce `channel_v1` (Binance TH, `r_earn = 0.0`): one-shot study (closed, NO-GO)

Spec `docs/TREND_CHANNEL_V1_SPEC.md`; pre-registration `.kiro/specs/channel-v1-study/`; PLAN `reports/channel-v1-study/PLAN.md` (run-set hash `9c77472a8168418ddaf6af6249de3b844488c24fa93c76e621ebdd1eda308812`, committed `154169d` before any price row was read); results `reports/channel-v1-study/{results.json,SUMMARY.md,verdict.json}`.

### 3.1 Verdict
**NO-GO.** Both pre-registered modes fail C1, C3 and C4. C2, C5 and C6 pass trivially or by construction.

| Mode | C1 | C2 | C3 | C4 | C5 | C6 |
|---|---|---|---|---|---|---|
| `1D_PURE` | FAIL | pass | FAIL | FAIL | pass | pass |
| `HYBRID_1D_4H` | FAIL | pass | FAIL | FAIL | pass | pass |

### 3.2 What the numbers say
- The standalone `channel_v1` sleeve opened **0 trades in all 12 runs** (3 cohorts x 2 modes x 2 costs). Profit factor, CAGR and median winner are therefore undefined or zero (C1, C3 fail); `HYBRID_1D_4H` produced 10 (P1) and 26 (P2) signals that were all skipped by the R:R >= 1.80 gate (`rr_below_min`).
- Combined 70/30 = the 70% `trend_v1` sleeve plus idle cash, so it is a scaled-down `trend_v1`: CAGR 9.7% vs 13.3% (P1), 3.0% vs 4.2% (P2), 1.8% vs 2.5% (P3) at 1.0x; Calmar 1.91 vs 2.01, 0.54 vs 0.56, 0.48 vs 0.49. C4 fails: no CAGR uplift and no Calmar gain.
- C5: 0 overlap bars, book and coin gaps <= 1e-9, 0 errors, 0 entries before `score_from` in all 12 runs (trivial for the channel sleeve with 0 trades; the trend sleeve ledger was audited the same way). C6: the 20 `trend_v1` hashes equal `reports/trend-v1-study/runs.json`, `git diff 43ca9e1` on the protected paths is empty, full suite 332 passed.
- Why no trades (diagnostic counts after the run, no parameter changed; BTCUSDT 2021-2026 daily table, 1,835 days): `regime_ok` holds on 193 days; on those days the daily low swept `KC_lower` on 2 days and daily RSI(14) was below 35 on 0 days. SOLUSDT: `regime_ok` 70 days, 0 sweeps, 0 RSI hits. The regime gate (price above SMA120, ER < 0.25, ADX < 22) and the failure-test entry (a 2-ATR lower-band sweep with oversold RSI) are almost mutually exclusive on daily bars: a 2-ATR drop normally lifts ER and ADX or breaks the SMA first.
- Unit tests (53 new, `tests/test_channel_v1.py`, `tests/test_channel_v1_r04.py`) cover the indicator math, the entry conditions on crafted rows, sizing, stop-before-TP ordering, ratchet, dust and base-coin fee conservation, cap and ranking, mutex, preemption and zero overlap on synthetic data.

### 3.3 Run disclosure
One run, no rerun, no `--force`. Data files are the same as in the closed `trend_v1` study; no window is unseen. Two modes tested without multiplicity adjustment. The motivation (idle USDT of `trend_v1`) is unchanged, but this spec's entry rule produces no tradable events on 2017-2026 data.

### 3.4 Conclusion
`channel_v1` as specified is closed. Its spans are spent: loosening the regime gate, the band multiple, the RSI threshold or the R:R hurdle is a new line with its own PLAN. `trend_v1` and its paper runner are untouched.
