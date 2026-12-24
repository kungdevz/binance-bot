| # | train start | train end | OOS start | OOS end | OOS days |
|---|---|---|---|---|---|
| 0 | 2021-11-22 | 2022-05-22 | 2022-05-29 | 2022-07-22 | 54 |
| 1 | 2022-01-22 | 2022-07-22 | 2022-07-29 | 2022-09-22 | 55 |
| 2 | 2022-03-22 | 2022-09-22 | 2022-09-29 | 2022-11-22 | 54 |
| 3 | 2022-05-22 | 2022-11-22 | 2022-11-29 | 2023-01-22 | 54 |
| 4 | 2022-07-22 | 2023-01-22 | 2023-01-29 | 2023-03-22 | 52 |
| 5 | 2022-09-22 | 2023-03-22 | 2023-03-29 | 2023-05-22 | 54 |
| 6 | 2022-11-22 | 2023-05-22 | 2023-05-29 | 2023-07-22 | 54 |
| 7 | 2023-01-22 | 2023-07-22 | 2023-07-29 | 2023-09-22 | 55 |
| 8 | 2023-03-22 | 2023-09-22 | 2023-09-29 | 2023-11-22 | 54 |
| 9 | 2023-05-22 | 2023-11-22 | 2023-11-29 | 2024-01-22 | 54 |
| 10 | 2023-07-22 | 2024-01-22 | 2024-01-29 | 2024-03-22 | 53 |
| 11 | 2023-09-22 | 2024-03-22 | 2024-03-29 | 2024-05-22 | 54 |
| 12 | 2023-11-22 | 2024-05-22 | 2024-05-29 | 2024-07-22 | 54 |
| 13 | 2024-01-22 | 2024-07-22 | 2024-07-29 | 2024-09-22 | 55 |
| 14 | 2024-03-22 | 2024-09-22 | 2024-09-29 | 2024-11-22 | 54 |
| 15 | 2024-05-22 | 2024-11-22 | 2024-11-29 | 2025-01-22 | 54 |
| 16 | 2024-07-22 | 2025-01-22 | 2025-01-29 | 2025-03-22 | 52 |
| 17 | 2024-09-22 | 2025-03-22 | 2025-03-29 | 2025-05-22 | 54 |
| 18 | 2024-11-22 | 2025-05-22 | 2025-05-29 | 2025-07-22 | 54 |
| 19 | 2025-01-22 | 2025-07-22 | 2025-07-29 | 2025-09-22 | 55 |
| 20 | 2025-03-22 | 2025-09-22 | 2025-09-29 | 2025-11-22 | 54 |
| 21 | 2025-05-22 | 2025-11-22 | 2025-11-29 | 2026-01-22 | 54 |
| 22 | 2025-07-22 | 2026-01-22 | 2026-01-29 | 2026-03-22 | 52 |
| 23 | 2025-09-22 | 2026-03-22 | 2026-03-29 | 2026-05-22 | 54 |
| 24 | 2025-11-22 | 2026-05-22 | 2026-05-29 | 2026-07-22 | 54 |
| 25 | 2026-01-22 | 2026-07-22 | 2026-07-29 | 2026-09-22 | 55 |
| 26 | 2026-03-22 | 2026-09-22 | 2026-09-29 | 2026-11-22 | 54 |

# pyramid-calibration-2: calibration study

**All out-of-sample numbers below are a selection set (calibration): choosing the best of 48 on them is biased upward. They are not an estimate of live performance. Only the untouched hold-out (R12) is unbiased.**

Windows: 27 (6-month train, 7-day embargo, 2-month OOS). Settings: 48 x 3 coins, each also at W x 0.85 and W x 1.15. Mode exit: X 0.3, VWAP-break trend exit (D_ATR < -1), scope grid / all; DDR reported, not an auto-reject.

## Decision

**NO-GO: the hold-out is NOT run; it stays unused for a revised design.**
- winner W80_k2.5_K0.2_exit-grid beats hold X (x 0.3) on equity MDD for 1 of 3 coins (needs 2)
- winner W80_k2.5_K0.2_exit-grid passes the 1.5x cost test on 0 of 3 coins (needs 2)

Winner by rubric: W80_k2.5_K0.2_exit-grid (max 100 points).

## Run checks

- runs 23472 (expected 23472), errors 0, max |cashflow_gap| 0.0000 USDT, warm-up bars scored: 0 -> PASS

## Rubric (stitched OOS, mean over coins)

| setting | status | safety | cash flow | efficiency | stability | total | mean OOS return | mean eqMDD | weekly cash flow USDT | % time all USDT | exits |
|---|---|---|---|---|---|---|---|---|---|---|---|
| W80_k2.5_K0.2_exit-grid | kept | 19.0 | 30.0 | 20.0 | 11.7 | 80.7 | 49.4% | 25.5% | 3.15 | 13% | 424 |
| W336_k2.0_K0.2_exit-grid | kept | 23.1 | 30.0 | 1.7 | 12.5 | 67.2 | 32.0% | 24.1% | 2.15 | 14% | 425 |
| W168_k2.5_K0.2_exit-grid | kept | 0.0 | 30.0 | 6.9 | 10.6 | 47.5 | 27.6% | 25.6% | 2.41 | 13% | 419 |
| W80_k1.6_K0.0_exit-grid | rejected | - | - | - | - | - | 19.2% | 25.6% | 1.00 | 13% | 416 |
| W80_k1.6_K0.0_exit-all | rejected | - | - | - | - | - | -4.1% | 26.9% | -1.07 | 10% | 306 |
| W80_k1.6_K0.2_exit-grid | rejected | - | - | - | - | - | 8.8% | 25.3% | 0.71 | 13% | 415 |
| W80_k1.6_K0.2_exit-all | rejected | - | - | - | - | - | -2.3% | 24.6% | -0.86 | 10% | 308 |
| W80_k2.0_K0.0_exit-grid | rejected | - | - | - | - | - | 2.0% | 27.0% | 0.65 | 13% | 418 |
| W80_k2.0_K0.0_exit-all | rejected | - | - | - | - | - | -1.9% | 24.9% | -1.05 | 10% | 309 |
| W80_k2.0_K0.2_exit-grid | rejected | - | - | - | - | - | 11.3% | 25.5% | 1.43 | 14% | 417 |
| W80_k2.0_K0.2_exit-all | rejected | - | - | - | - | - | 7.8% | 23.5% | -0.60 | 11% | 304 |
| W80_k2.5_K0.0_exit-grid | rejected | - | - | - | - | - | 22.0% | 25.5% | 1.40 | 13% | 418 |
| W80_k2.5_K0.0_exit-all | rejected | - | - | - | - | - | 15.6% | 22.9% | -0.71 | 11% | 311 |
| W80_k2.5_K0.2_exit-all | rejected | - | - | - | - | - | 25.9% | 22.1% | -0.87 | 11% | 310 |
| W168_k1.6_K0.0_exit-grid | rejected | - | - | - | - | - | 11.5% | 31.8% | 0.95 | 13% | 418 |
| W168_k1.6_K0.0_exit-all | rejected | - | - | - | - | - | 1.0% | 27.0% | -1.09 | 10% | 303 |
| W168_k1.6_K0.2_exit-grid | rejected | - | - | - | - | - | 4.2% | 31.9% | 1.00 | 13% | 425 |
| W168_k1.6_K0.2_exit-all | rejected | - | - | - | - | - | 0.4% | 25.3% | -1.16 | 10% | 306 |
| W168_k2.0_K0.0_exit-grid | rejected | - | - | - | - | - | 21.3% | 26.1% | 1.18 | 13% | 426 |
| W168_k2.0_K0.0_exit-all | rejected | - | - | - | - | - | -1.8% | 25.2% | -0.99 | 10% | 312 |
| W168_k2.0_K0.2_exit-grid | rejected | - | - | - | - | - | 28.9% | 25.8% | 1.80 | 13% | 425 |
| W168_k2.0_K0.2_exit-all | rejected | - | - | - | - | - | 3.5% | 21.3% | -0.88 | 11% | 307 |
| W168_k2.5_K0.0_exit-grid | rejected | - | - | - | - | - | 9.9% | 25.2% | 1.10 | 13% | 421 |
| W168_k2.5_K0.0_exit-all | rejected | - | - | - | - | - | -3.4% | 25.9% | -1.42 | 10% | 305 |
| W168_k2.5_K0.2_exit-all | rejected | - | - | - | - | - | 11.0% | 22.0% | -0.96 | 11% | 306 |
| W336_k1.6_K0.0_exit-grid | rejected | - | - | - | - | - | 11.5% | 34.6% | 2.09 | 11% | 360 |
| W336_k1.6_K0.0_exit-all | rejected | - | - | - | - | - | 4.3% | 31.1% | -0.82 | 9% | 261 |
| W336_k1.6_K0.2_exit-grid | rejected | - | - | - | - | - | 19.0% | 32.5% | 2.35 | 11% | 361 |
| W336_k1.6_K0.2_exit-all | rejected | - | - | - | - | - | 8.9% | 31.4% | -0.57 | 9% | 257 |
| W336_k2.0_K0.0_exit-grid | rejected | - | - | - | - | - | 25.2% | 25.8% | 1.35 | 13% | 412 |
| W336_k2.0_K0.0_exit-all | rejected | - | - | - | - | - | 12.3% | 24.6% | -1.10 | 10% | 301 |
| W336_k2.0_K0.2_exit-all | rejected | - | - | - | - | - | 12.9% | 22.4% | -0.86 | 11% | 304 |
| W336_k2.5_K0.0_exit-grid | rejected | - | - | - | - | - | 11.0% | 25.1% | 0.70 | 13% | 421 |
| W336_k2.5_K0.0_exit-all | rejected | - | - | - | - | - | 10.3% | 24.2% | -0.99 | 11% | 308 |
| W336_k2.5_K0.2_exit-grid | rejected | - | - | - | - | - | 16.2% | 24.4% | 1.47 | 13% | 416 |
| W336_k2.5_K0.2_exit-all | rejected | - | - | - | - | - | 11.8% | 21.9% | -1.31 | 11% | 311 |
| W720_k1.6_K0.0_exit-grid | rejected | - | - | - | - | - | -17.3% | 49.8% | 2.31 | 9% | 282 |
| W720_k1.6_K0.0_exit-all | rejected | - | - | - | - | - | -25.3% | 51.4% | 0.52 | 7% | 211 |
| W720_k1.6_K0.2_exit-grid | rejected | - | - | - | - | - | -18.5% | 48.2% | 2.51 | 9% | 287 |
| W720_k1.6_K0.2_exit-all | rejected | - | - | - | - | - | -23.6% | 49.4% | 0.55 | 7% | 212 |
| W720_k2.0_K0.0_exit-grid | rejected | - | - | - | - | - | 20.3% | 43.1% | 3.52 | 11% | 347 |
| W720_k2.0_K0.0_exit-all | rejected | - | - | - | - | - | -3.7% | 38.4% | 0.29 | 8% | 254 |
| W720_k2.0_K0.2_exit-grid | rejected | - | - | - | - | - | 11.1% | 45.0% | 3.50 | 11% | 349 |
| W720_k2.0_K0.2_exit-all | rejected | - | - | - | - | - | 4.6% | 37.0% | 0.32 | 8% | 248 |
| W720_k2.5_K0.0_exit-grid | rejected | - | - | - | - | - | 22.0% | 29.1% | 2.16 | 13% | 410 |
| W720_k2.5_K0.0_exit-all | rejected | - | - | - | - | - | 12.1% | 25.0% | -0.69 | 10% | 297 |
| W720_k2.5_K0.2_exit-grid | rejected | - | - | - | - | - | 44.4% | 28.5% | 2.89 | 13% | 405 |
| W720_k2.5_K0.2_exit-all | rejected | - | - | - | - | - | 16.8% | 25.0% | -0.72 | 10% | 299 |

Auto-rejected settings: 45 of 48. Reasons (first coin shown per setting):

- W80_k1.6_K0.0_exit-grid: BTCUSDT: profit factor 1.23 < 1.5 (+3 more)
- W80_k1.6_K0.0_exit-all: BTCUSDT: profit factor 0.95 < 1.5 (+2 more)
- W80_k1.6_K0.2_exit-grid: BTCUSDT: profit factor 1.10 < 1.5 (+3 more)
- W80_k1.6_K0.2_exit-all: BTCUSDT: profit factor 0.94 < 1.5 (+2 more)
- W80_k2.0_K0.0_exit-grid: BTCUSDT: profit factor 1.10 < 1.5 (+3 more)
- W80_k2.0_K0.0_exit-all: BTCUSDT: profit factor 0.91 < 1.5 (+3 more)
- W80_k2.0_K0.2_exit-grid: BTCUSDT: profit factor 1.23 < 1.5 (+1 more)
- W80_k2.0_K0.2_exit-all: BTCUSDT: profit factor 0.95 < 1.5 (+2 more)
- W80_k2.5_K0.0_exit-grid: BTCUSDT: profit factor 1.38 < 1.5 (+2 more)
- W80_k2.5_K0.0_exit-all: BTCUSDT: profit factor 1.00 < 1.5 (+2 more)
- W80_k2.5_K0.2_exit-all: BTCUSDT: profit factor 0.89 < 1.5 (+2 more)
- W168_k1.6_K0.0_exit-grid: BTCUSDT: profit factor 1.22 < 1.5 (+4 more)
- W168_k1.6_K0.0_exit-all: BTCUSDT: profit factor 0.95 < 1.5 (+3 more)
- W168_k1.6_K0.2_exit-grid: BTCUSDT: equity MDD 32.1% > 30% (+4 more)
- W168_k1.6_K0.2_exit-all: BTCUSDT: profit factor 0.90 < 1.5 (+3 more)
- W168_k2.0_K0.0_exit-grid: BTCUSDT: profit factor 1.26 < 1.5 (+2 more)
- W168_k2.0_K0.0_exit-all: BTCUSDT: profit factor 0.87 < 1.5 (+2 more)
- W168_k2.0_K0.2_exit-grid: BTCUSDT: profit factor 1.37 < 1.5 (+1 more)
- W168_k2.0_K0.2_exit-all: BTCUSDT: profit factor 0.92 < 1.5 (+2 more)
- W168_k2.5_K0.0_exit-grid: BTCUSDT: profit factor 1.31 < 1.5 (+2 more)
- W168_k2.5_K0.0_exit-all: BTCUSDT: profit factor 0.83 < 1.5 (+3 more)
- W168_k2.5_K0.2_exit-all: BTCUSDT: profit factor 0.96 < 1.5 (+2 more)
- W336_k1.6_K0.0_exit-grid: BTCUSDT: equity MDD 38.7% > 30% (+2 more)
- W336_k1.6_K0.0_exit-all: BTCUSDT: profit factor 0.86 < 1.5 (+3 more)
- W336_k1.6_K0.2_exit-grid: BTCUSDT: equity MDD 31.9% > 30% (+2 more)
- W336_k1.6_K0.2_exit-all: BTCUSDT: equity MDD 39.2% > 30% (+4 more)
- W336_k2.0_K0.0_exit-grid: BTCUSDT: profit factor 1.38 < 1.5 (+2 more)
- W336_k2.0_K0.0_exit-all: BTCUSDT: profit factor 0.90 < 1.5 (+2 more)
- W336_k2.0_K0.2_exit-all: BTCUSDT: profit factor 0.91 < 1.5 (+2 more)
- W336_k2.5_K0.0_exit-grid: BTCUSDT: profit factor 1.11 < 1.5 (+2 more)

## Benchmarks on the same OOS windows (1,000 USDT per window, chained)

| coin | hold X (x 0.3) return | hold X eqMDD | buy&hold return | buy&hold eqMDD |
|---|---|---|---|---|
| BTCUSDT | 37.3% | 20.2% | 82.6% | 55.3% |
| ETHUSDT | 12.3% | 26.4% | -19.9% | 68.1% |
| BNBUSDT | 22.3% | 24.3% | 33.7% | 61.9% |

Current engine: not rerun on these windows (it needs the local DynamoDB stack and perp data). Reference only: `docs/BACKTEST_RESULTS.md` reports no current-engine variant profitable on average, losing 19-37% over 2021-12 to 2026-12.

## Winner W80_k2.5_K0.2_exit-grid: pass rule (beats hold X on stitched OOS return and equity MDD on at least 2 of 3 coins each, and stays positive without its best window on 2 of 3)

| coin | OOS return | hold X return | OOS eqMDD | hold X eqMDD | beats |
|---|---|---|---|---|---|
| BTCUSDT | 46.7% | 37.3% | 22.1% | 20.2% | no |
| ETHUSDT | 38.4% | 12.3% | 24.9% | 26.4% | yes |
| BNBUSDT | 63.1% | 22.3% | 29.4% | 24.3% | no |

| coin | mean window | worst window | % windows > 0 | WFE |
|---|---|---|---|---|
| BTCUSDT | 1.8% | -10.9% | 59% | 49% |
| ETHUSDT | 1.5% | -13.3% | 56% | 65% |
| BNBUSDT | 2.5% | -9.8% | 52% | 281% |

Stress on the full calibration period (W x 0.85 / x 1.15, 1.5x costs, adverse path):

# W80_k2.5_K0.2_exit-grid: stress tests

| variant | coin | final | CAGR | eqMDD | PF | fee drag | wk yield | Sharpe |
|---|---|---|---|---|---|---|---|---|
| base | BTCUSDT | 1227 | 4.1% | 32.5% | 1.38 | 7.8% | 0.098% | 0.35 |
| base | ETHUSDT | 1091 | 1.7% | 35.8% | 1.14 | 8.0% | 0.040% | 0.20 |
| base | BNBUSDT | 1026 | 0.5% | 26.6% | 1.08 | 7.3% | 0.023% | 0.13 |
| w_minus | BTCUSDT | 1355 | 6.1% | 33.4% | 1.73 | 6.5% | 0.175% | 0.46 |
| w_minus | ETHUSDT | 1117 | 2.2% | 35.4% | 1.18 | 8.1% | 0.051% | 0.24 |
| w_minus | BNBUSDT | 1351 | 6.1% | 27.4% | 1.53 | 5.1% | 0.145% | 0.40 |
| w_plus | BTCUSDT | 1343 | 6.0% | 24.9% | 1.56 | 7.6% | 0.142% | 0.50 |
| w_plus | ETHUSDT | 1102 | 1.9% | 36.0% | 1.16 | 6.9% | 0.046% | 0.21 |
| w_plus | BNBUSDT | 1021 | 0.4% | 26.0% | 1.08 | 7.5% | 0.020% | 0.12 |
| cost_1.5x | BTCUSDT | 1180 | 3.3% | 33.8% | 1.30 | 12.0% | 0.081% | 0.30 |
| cost_1.5x | ETHUSDT | 1079 | 1.5% | 35.9% | 1.12 | 11.9% | 0.036% | 0.19 |
| cost_1.5x | BNBUSDT | 932 | -1.4% | 28.5% | 0.94 | 12.3% | -0.016% | 0.03 |
| adverse | BTCUSDT | 1341 | 5.9% | 23.4% | 1.59 | 7.4% | 0.142% | 0.55 |
| adverse | ETHUSDT | 1152 | 2.8% | 35.7% | 1.22 | 6.9% | 0.064% | 0.28 |
| adverse | BNBUSDT | 960 | -0.8% | 26.9% | 1.00 | 8.6% | -0.000% | 0.06 |

Manual §8.3 pass test at 1.5x costs (profit factor > 1.5 and positive mean weekly net cash flow): BTCUSDT: FAIL, ETHUSDT: FAIL, BNBUSDT: FAIL



## Crash set 2022-05 to 2022-12 (survival test, not used for ranking)

| setting | BTCUSDT return / eqMDD | ETHUSDT return / eqMDD | BNBUSDT return / eqMDD |
|---|---|---|---|
| W80_k1.6_K0.0_exit-grid | -17.8% / 20.0% | -21.3% / 27.2% | 8.6% / 19.3% |
| W80_k1.6_K0.0_exit-all | -9.5% / 13.5% | -1.5% / 10.8% | 5.2% / 13.2% |
| W80_k1.6_K0.2_exit-grid | -18.0% / 20.0% | -19.4% / 27.1% | 9.5% / 19.6% |
| W80_k1.6_K0.2_exit-all | -9.8% / 13.4% | -0.7% / 10.8% | 5.0% / 13.1% |
| W80_k2.0_K0.0_exit-grid | -16.9% / 19.0% | -9.0% / 27.2% | -6.5% / 24.6% |
| W80_k2.0_K0.0_exit-all | -9.7% / 13.5% | -3.3% / 11.0% | 5.9% / 12.8% |
| W80_k2.0_K0.2_exit-grid | -17.0% / 19.0% | -5.4% / 27.0% | -9.0% / 25.4% |
| W80_k2.0_K0.2_exit-all | -11.6% / 14.3% | -3.6% / 11.0% | 5.6% / 12.8% |
| W80_k2.5_K0.0_exit-grid | -16.9% / 19.2% | -7.8% / 27.2% | -12.5% / 26.7% |
| W80_k2.5_K0.0_exit-all | -8.8% / 13.3% | -1.1% / 11.7% | 3.0% / 13.7% |
| W80_k2.5_K0.2_exit-grid | -20.0% / 22.0% | -6.7% / 27.1% | -13.3% / 27.8% |
| W80_k2.5_K0.2_exit-all | -12.1% / 15.2% | -1.8% / 11.3% | 2.2% / 13.8% |
| W168_k1.6_K0.0_exit-grid | -26.1% / 30.8% | -19.2% / 27.9% | 2.3% / 19.4% |
| W168_k1.6_K0.0_exit-all | -10.6% / 14.1% | -7.8% / 12.1% | 6.0% / 12.9% |
| W168_k1.6_K0.2_exit-grid | -22.1% / 24.4% | -17.8% / 28.1% | 0.0% / 20.0% |
| W168_k1.6_K0.2_exit-all | -14.5% / 17.4% | -8.1% / 12.0% | 4.4% / 13.2% |
| W168_k2.0_K0.0_exit-grid | -17.4% / 19.8% | -11.1% / 27.9% | -11.7% / 26.1% |
| W168_k2.0_K0.0_exit-all | -9.7% / 13.4% | -5.3% / 11.6% | 2.1% / 13.4% |
| W168_k2.0_K0.2_exit-grid | -18.9% / 24.6% | -3.9% / 27.6% | -3.3% / 19.6% |
| W168_k2.0_K0.2_exit-all | -14.2% / 17.0% | -5.9% / 11.9% | 1.5% / 13.3% |
| W168_k2.5_K0.0_exit-grid | -18.9% / 21.2% | -11.6% / 27.6% | -12.4% / 26.7% |
| W168_k2.5_K0.0_exit-all | -12.1% / 16.3% | -2.7% / 11.7% | 1.5% / 13.4% |
| W168_k2.5_K0.2_exit-grid | -28.3% / 32.0% | -11.3% / 27.3% | -14.3% / 28.2% |
| W168_k2.5_K0.2_exit-all | -13.1% / 16.3% | -2.8% / 11.8% | 0.8% / 13.9% |
| W336_k1.6_K0.0_exit-grid | -2.2% / 18.5% | -36.0% / 55.7% | -31.0% / 49.8% |
| W336_k1.6_K0.0_exit-all | -10.7% / 21.3% | -6.7% / 17.5% | -8.6% / 49.8% |
| W336_k1.6_K0.2_exit-grid | -1.9% / 18.5% | -27.8% / 55.7% | -30.4% / 49.9% |
| W336_k1.6_K0.2_exit-all | -11.7% / 21.9% | -10.2% / 17.9% | -9.0% / 49.9% |
| W336_k2.0_K0.0_exit-grid | -16.4% / 22.4% | -11.8% / 28.5% | 1.9% / 19.7% |
| W336_k2.0_K0.0_exit-all | -1.7% / 14.7% | -3.2% / 12.5% | 6.0% / 12.6% |
| W336_k2.0_K0.2_exit-grid | -19.2% / 24.3% | -10.2% / 28.3% | 2.2% / 19.9% |
| W336_k2.0_K0.2_exit-all | -10.5% / 19.7% | -5.4% / 13.2% | 4.6% / 12.1% |
| W336_k2.5_K0.0_exit-grid | -20.4% / 23.0% | -16.8% / 28.0% | -9.8% / 20.5% |
| W336_k2.5_K0.0_exit-all | -11.1% / 16.3% | -5.0% / 12.1% | 1.5% / 12.2% |
| W336_k2.5_K0.2_exit-grid | -24.1% / 26.9% | -15.0% / 27.8% | -9.8% / 19.9% |
| W336_k2.5_K0.2_exit-all | -11.1% / 15.2% | -4.0% / 12.0% | 1.9% / 11.9% |
| W720_k1.6_K0.0_exit-grid | -56.2% / 59.6% | -55.8% / 67.1% | -20.1% / 48.6% |
| W720_k1.6_K0.0_exit-all | -56.2% / 59.6% | -55.8% / 67.1% | -10.2% / 21.1% |
| W720_k1.6_K0.2_exit-grid | -56.2% / 59.5% | -55.9% / 67.2% | -26.3% / 49.3% |
| W720_k1.6_K0.2_exit-all | -56.2% / 59.5% | -55.9% / 67.2% | -10.8% / 20.7% |
| W720_k2.0_K0.0_exit-grid | -0.2% / 18.4% | -37.2% / 63.3% | -33.5% / 49.8% |
| W720_k2.0_K0.0_exit-all | -3.9% / 19.1% | -17.6% / 55.6% | -12.1% / 49.8% |
| W720_k2.0_K0.2_exit-grid | -24.9% / 29.9% | -37.8% / 62.9% | -33.5% / 50.0% |
| W720_k2.0_K0.2_exit-all | -3.6% / 18.5% | -18.3% / 54.8% | -12.5% / 50.0% |
| W720_k2.5_K0.0_exit-grid | -18.8% / 21.3% | -17.9% / 27.6% | -3.2% / 20.1% |
| W720_k2.5_K0.0_exit-all | -10.1% / 16.4% | -3.2% / 12.7% | 4.1% / 13.7% |
| W720_k2.5_K0.2_exit-grid | -19.7% / 22.3% | -20.6% / 28.5% | 1.3% / 21.4% |
| W720_k2.5_K0.2_exit-all | -10.4% / 15.1% | -2.6% / 12.6% | 3.3% / 14.1% |

## Asset screening (manual Category 1)

| coin | annual vol | listing age (y) | mean 24h quote volume |
|---|---|---|---|
| BTCUSDT | 52% | 4.3 | 2.32e+09 |
| ETHUSDT | 69% | 4.3 | 1.15e+09 |
| BNBUSDT | 57% | 4.0 | 2.05e+08 |
