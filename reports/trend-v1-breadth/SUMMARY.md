# Trend v1 breadth study: SUMMARY

Run-set hash `3c50847555c2e3f01c03c5c46fcabf29751f961a2a72c19f3d631fa2432c2678`; PLAN commit `85daaf597f6c9784271fab2239959d8113432331`; forced rerun: False.

## Verdict: **NO-GO**
Decisive: cohort B1, risk_per_trade 0.01 (the primary mechanism gate). An arm (A1 or A2) ADVANCES iff, matched to the A0 baseline of the same cohort window, risk and cost: (hard) Core MDD <= 0.20 / 0.22 at 1.0x / 1.5x; bootstrap MDD 95th percentile <= 0.25 / 0.30; I_op min >= 0.85 / 0.80 and I_op end >= 1.00 (1.0x); profit factor >= 1.30 / 1.20; book and coin gaps <= 1e-9 and 0 errors; and (uplift) trades per year >= 1.4x baseline (1.0x); utilization above baseline (1.0x); CAGR >= baseline at 1.0x, at 1.5x and at the 25th percentile of the slippage Monte Carlo (each cost level against its own baseline); Core MDD <= baseline + 3.0 pp / + 4.0 pp; and at least 3 of 4 leave-one-coin-out runs with CAGR >= baseline and Core MDD <= baseline + 3.0 pp (1.0x) and + 4.0 pp (1.5x), both cost levels required for a drop to count. If both arms pass, the higher 1.5x Calmar wins. The study is INVALID (no verdict) if any run errors, any run has a conservation gap above 1e-9 or a trade before score_from, or the A0 reproduction of P2 at risk 0.01 differs from reports/trend-v1-study/results.json in any compared field. B2 and risk 0.02 are reported only.

### A1 breadth_slot_cap (B1, risk 0.01): FAIL
- hard: bootstrap_mdd95 ok, conservation ok, core_mdd ok, i_op ok, profit_factor ok
- uplift: cagr_1.0x FAIL, cagr_1.5x FAIL, jackknife_3_of_4 FAIL, mc_p25_cagr FAIL, mdd_vs_baseline FAIL, trades_per_year ok, utilization ok
- jackknife (drop -> pass): AAVEUSDT ok, NEARUSDT FAIL, UNIUSDT ok, XRPUSDT FAIL
### A2 breadth_open_heat (B1, risk 0.01): FAIL
- hard: bootstrap_mdd95 ok, conservation ok, core_mdd ok, i_op ok, profit_factor ok
- uplift: cagr_1.0x ok, cagr_1.5x ok, jackknife_3_of_4 FAIL, mc_p25_cagr ok, mdd_vs_baseline FAIL, trades_per_year ok, utilization ok
- jackknife (drop -> pass): AAVEUSDT FAIL, NEARUSDT FAIL, UNIUSDT FAIL, XRPUSDT FAIL

## P2 reproduction (A0, risk 0.01, P2 window) against reports/trend-v1-study/results.json
- P2:A0:r0.01:x1.0 vs P2:e0.000:x1.0: identical
- P2:A0:r0.01:x1.5 vs P2:e0.000:x1.5: identical

## Core runs
| Run | Score from | CAGR | MDD | I_op min / end | Calmar | PF | Trades/yr | Util | Max conc. | Rejects | Boot MDD p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B1:A0:r0.01:x1.0 | 2021-12-13 | 4.2% | 7.5% | 0.956 / 1.179 | 0.56 | 1.83 | 17.31 | 7.2% | 4 | 0 | 17.1% |
| B1:A0:r0.01:x1.5 | 2021-12-13 | 4.0% | 7.6% | 0.955 / 1.170 | 0.52 | 1.78 | 17.31 | 7.2% | 4 | 0 | 17.6% |
| B1:A0:r0.02:x1.0 | 2021-12-13 | 7.3% | 13.7% | 0.913 / 1.342 | 0.54 | 1.72 | 17.31 | 13.8% | 4 | 0 | 30.9% |
| B1:A0:r0.02:x1.5 | 2021-12-13 | 7.0% | 13.9% | 0.911 / 1.319 | 0.50 | 1.67 | 17.31 | 13.8% | 4 | 0 | 31.5% |
| B1:A1:r0.01:x1.0 | 2021-12-13 | 3.7% | 11.9% | 0.941 / 1.140 | 0.31 | 1.47 | 26.85 | 8.3% | 4 | 109 | 22.2% |
| B1:A1:r0.01:x1.5 | 2021-12-13 | 3.5% | 12.4% | 0.939 / 1.128 | 0.28 | 1.43 | 26.85 | 8.3% | 4 | 109 | 22.7% |
| B1:A1:r0.02:x1.0 | 2021-12-13 | 6.7% | 20.6% | 0.894 / 1.298 | 0.32 | 1.44 | 26.85 | 15.4% | 4 | 109 | 37.4% |
| B1:A1:r0.02:x1.5 | 2021-12-13 | 6.2% | 21.4% | 0.890 / 1.270 | 0.29 | 1.41 | 26.85 | 15.4% | 4 | 109 | 38.2% |
| B1:A2:r0.01:x1.0 | 2021-12-13 | 5.5% | 13.9% | 0.911 / 1.173 | 0.40 | 1.61 | 32.02 | 9.9% | 6 | 25 | 24.8% |
| B1:A2:r0.01:x1.5 | 2021-12-13 | 5.0% | 15.1% | 0.907 / 1.143 | 0.33 | 1.53 | 32.02 | 9.9% | 6 | 26 | 25.9% |
| B1:A2:r0.02:x1.0 | 2021-12-13 | 8.7% | 21.7% | 0.831 / 1.333 | 0.40 | 1.51 | 32.02 | 17.9% | 6 | 19 | 41.0% |
| B1:A2:r0.02:x1.5 | 2021-12-13 | 8.1% | 22.1% | 0.825 / 1.296 | 0.37 | 1.47 | 32.02 | 17.9% | 6 | 20 | 41.8% |
| B2:A0:r0.01:x1.0 | 2023-09-01 | 7.4% | 7.5% | 0.999 / 1.223 | 0.98 | 2.46 | 18.73 | 8.5% | 4 | 0 | n/a |
| B2:A0:r0.01:x1.5 | 2023-09-01 | 7.2% | 7.7% | 0.999 / 1.215 | 0.93 | 2.39 | 18.73 | 8.5% | 4 | 0 | n/a |
| B2:A0:r0.02:x1.0 | 2023-09-01 | 13.8% | 13.7% | 0.998 / 1.444 | 1.01 | 2.27 | 18.73 | 16.1% | 4 | 0 | n/a |
| B2:A0:r0.02:x1.5 | 2023-09-01 | 13.4% | 13.9% | 0.998 / 1.426 | 0.96 | 2.21 | 18.73 | 16.1% | 4 | 0 | n/a |
| B2:A1:r0.01:x1.0 | 2023-09-01 | 6.5% | 11.3% | 0.994 / 1.152 | 0.58 | 1.65 | 31.42 | 9.5% | 4 | 125 | n/a |
| B2:A1:r0.01:x1.5 | 2023-09-01 | 6.3% | 11.7% | 0.994 / 1.143 | 0.54 | 1.62 | 31.42 | 9.5% | 4 | 125 | n/a |
| B2:A1:r0.02:x1.0 | 2023-09-01 | 12.0% | 20.1% | 0.993 / 1.330 | 0.60 | 1.61 | 31.42 | 17.5% | 4 | 125 | n/a |
| B2:A1:r0.02:x1.5 | 2023-09-01 | 11.5% | 20.8% | 0.993 / 1.310 | 0.55 | 1.58 | 31.42 | 17.5% | 4 | 125 | n/a |
| B2:A2:r0.01:x1.0 | 2023-09-01 | 10.4% | 12.9% | 0.994 / 1.224 | 0.81 | 1.94 | 38.68 | 11.8% | 6 | 40 | n/a |
| B2:A2:r0.01:x1.5 | 2023-09-01 | 9.7% | 14.0% | 0.994 / 1.196 | 0.69 | 1.84 | 38.68 | 11.7% | 6 | 41 | n/a |
| B2:A2:r0.02:x1.0 | 2023-09-01 | 18.2% | 19.9% | 0.993 / 1.485 | 0.91 | 1.81 | 38.68 | 21.1% | 6 | 32 | n/a |
| B2:A2:r0.02:x1.5 | 2023-09-01 | 17.5% | 20.2% | 0.993 / 1.457 | 0.87 | 1.78 | 38.68 | 21.1% | 6 | 32 | n/a |

## V2 slippage Monte Carlo (B1, risk 0.01; 2x-6x slippage on XRP, UNI, NEAR, AAVE)
| Config | Trials | CAGR p05 | p25 | p50 | p75 | MDD p50 | MDD p95 |
|---|---|---|---|---|---|---|---|
| B1:A1:r0.01:x1.0:mc | 1000 | 3.6% | 3.6% | 3.6% | 3.7% | 12.1% | 12.1% |
| B1:A1:r0.01:x1.5:mc | 1000 | 3.3% | 3.4% | 3.4% | 3.4% | 12.6% | 12.7% |
| B1:A2:r0.01:x1.0:mc | 1000 | 5.1% | 5.2% | 5.2% | 5.2% | 15.0% | 15.0% |
| B1:A2:r0.01:x1.5:mc | 1000 | 4.8% | 4.8% | 4.8% | 4.9% | 15.3% | 15.3% |

## V3 leave-one-coin-out (B1, risk 0.01)
| Run | CAGR | MDD | PF | Trades/yr |
|---|---|---|---|---|
| B1:A1:r0.01:x1.0:drop-XRPUSDT | 4.0% | 10.2% | 1.57 | 24.86 |
| B1:A1:r0.01:x1.0:drop-UNIUSDT | 4.7% | 8.7% | 1.71 | 24.07 |
| B1:A1:r0.01:x1.0:drop-NEARUSDT | 2.5% | 11.0% | 1.33 | 25.46 |
| B1:A1:r0.01:x1.0:drop-AAVEUSDT | 6.5% | 9.1% | 2.00 | 23.87 |
| B1:A1:r0.01:x1.5:drop-XRPUSDT | 3.8% | 10.7% | 1.53 | 24.86 |
| B1:A1:r0.01:x1.5:drop-UNIUSDT | 4.5% | 8.9% | 1.67 | 24.07 |
| B1:A1:r0.01:x1.5:drop-NEARUSDT | 2.3% | 11.1% | 1.29 | 25.46 |
| B1:A1:r0.01:x1.5:drop-AAVEUSDT | 6.3% | 9.2% | 1.95 | 23.87 |
| B1:A2:r0.01:x1.0:drop-XRPUSDT | 4.0% | 13.5% | 1.46 | 29.64 |
| B1:A2:r0.01:x1.0:drop-UNIUSDT | 6.0% | 13.3% | 1.74 | 28.64 |
| B1:A2:r0.01:x1.0:drop-NEARUSDT | 4.3% | 12.7% | 1.49 | 29.44 |
| B1:A2:r0.01:x1.0:drop-AAVEUSDT | 7.3% | 10.8% | 1.92 | 28.05 |
| B1:A2:r0.01:x1.5:drop-XRPUSDT | 3.5% | 14.9% | 1.39 | 29.64 |
| B1:A2:r0.01:x1.5:drop-UNIUSDT | 5.7% | 13.5% | 1.69 | 28.64 |
| B1:A2:r0.01:x1.5:drop-NEARUSDT | 4.0% | 12.9% | 1.45 | 29.44 |
| B1:A2:r0.01:x1.5:drop-AAVEUSDT | 7.1% | 11.0% | 1.87 | 28.05 |

## Trades per coin (core runs, 1.0x, risk 0.01)
| Run | Coin | Trades | Wins | Net PnL (USDT) |
|---|---|---|---|---|
| B1:A0:r0.01:x1.0 | BNBUSDT | 23 | 9 | 2098 |
| B1:A0:r0.01:x1.0 | BTCUSDT | 20 | 10 | 4162 |
| B1:A0:r0.01:x1.0 | ETHUSDT | 21 | 9 | 1356 |
| B1:A0:r0.01:x1.0 | SOLUSDT | 23 | 7 | 1500 |
| B1:A1:r0.01:x1.0 | AAVEUSDT | 19 | 1 | -3496 |
| B1:A1:r0.01:x1.0 | BNBUSDT | 19 | 8 | 2023 |
| B1:A1:r0.01:x1.0 | BTCUSDT | 18 | 10 | 4536 |
| B1:A1:r0.01:x1.0 | ETHUSDT | 16 | 7 | 908 |
| B1:A1:r0.01:x1.0 | NEARUSDT | 16 | 7 | 2064 |
| B1:A1:r0.01:x1.0 | SOLUSDT | 18 | 5 | 807 |
| B1:A1:r0.01:x1.0 | UNIUSDT | 19 | 7 | -49 |
| B1:A1:r0.01:x1.0 | XRPUSDT | 10 | 6 | 1270 |
| B1:A2:r0.01:x1.0 | AAVEUSDT | 26 | 4 | -3391 |
| B1:A2:r0.01:x1.0 | BNBUSDT | 20 | 9 | 2248 |
| B1:A2:r0.01:x1.0 | BTCUSDT | 20 | 10 | 3901 |
| B1:A2:r0.01:x1.0 | ETHUSDT | 20 | 9 | 1682 |
| B1:A2:r0.01:x1.0 | NEARUSDT | 17 | 9 | 3558 |
| B1:A2:r0.01:x1.0 | SOLUSDT | 22 | 6 | 1164 |
| B1:A2:r0.01:x1.0 | UNIUSDT | 20 | 9 | 606 |
| B1:A2:r0.01:x1.0 | XRPUSDT | 16 | 8 | 2657 |
| B2:A0:r0.01:x1.0 | BNBUSDT | 17 | 8 | 2792 |
| B2:A0:r0.01:x1.0 | BTCUSDT | 15 | 8 | 3311 |
| B2:A0:r0.01:x1.0 | ETHUSDT | 13 | 7 | 1885 |
| B2:A0:r0.01:x1.0 | SOLUSDT | 17 | 6 | 2616 |
| B2:A1:r0.01:x1.0 | AAVEUSDT | 15 | 1 | -2719 |
| B2:A1:r0.01:x1.0 | BNBUSDT | 14 | 7 | 2259 |
| B2:A1:r0.01:x1.0 | BTCUSDT | 13 | 8 | 3637 |
| B2:A1:r0.01:x1.0 | ETHUSDT | 7 | 4 | 1160 |
| B2:A1:r0.01:x1.0 | NEARUSDT | 11 | 6 | 2623 |
| B2:A1:r0.01:x1.0 | SOLUSDT | 13 | 4 | 1637 |
| B2:A1:r0.01:x1.0 | SUIUSDT | 13 | 3 | -536 |
| B2:A1:r0.01:x1.0 | UNIUSDT | 12 | 4 | 131 |
| B2:A1:r0.01:x1.0 | XRPUSDT | 6 | 3 | 1117 |
| B2:A2:r0.01:x1.0 | AAVEUSDT | 19 | 3 | -2452 |
| B2:A2:r0.01:x1.0 | BNBUSDT | 14 | 8 | 2991 |
| B2:A2:r0.01:x1.0 | BTCUSDT | 15 | 8 | 3109 |
| B2:A2:r0.01:x1.0 | ETHUSDT | 12 | 7 | 2304 |
| B2:A2:r0.01:x1.0 | NEARUSDT | 12 | 7 | 4192 |
| B2:A2:r0.01:x1.0 | SOLUSDT | 16 | 5 | 2280 |
| B2:A2:r0.01:x1.0 | SUIUSDT | 17 | 5 | -889 |
| B2:A2:r0.01:x1.0 | UNIUSDT | 13 | 5 | 581 |
| B2:A2:r0.01:x1.0 | XRPUSDT | 10 | 5 | 3447 |

Disclosure: all price files were loaded in earlier studies; no window is unseen (PLAN.md).
