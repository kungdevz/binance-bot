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
