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

# pyramid-calibration: calibration study

**All out-of-sample numbers below are a selection set (calibration): choosing the best of 24 on them is biased upward. They are not an estimate of live performance. Only the untouched hold-out (R12) is unbiased.**

Windows: 27 (6-month train, 7-day embargo, 2-month OOS). Settings: 24 x 3 coins, each also at W x 0.85 and W x 1.15.

## Decision

**NO-GO: the hold-out is NOT run; it stays unused for a revised design.**
- every setting was auto-rejected: no winner

Winner by rubric: none (max 100 points).

## Run checks

- runs 11736 (expected 11736), errors 0, max |cashflow_gap| 0.0000 USDT, warm-up bars scored: 0 -> PASS

## Rubric (stitched OOS, mean over coins)

| setting | status | safety | cash flow | efficiency | stability | total | mean OOS return | mean eqMDD |
|---|---|---|---|---|---|---|---|---|
| W80_k1.6_K0.0 | rejected | - | - | - | - | - | -15.9% | 53.6% |
| W80_k1.6_K0.2 | rejected | - | - | - | - | - | -23.5% | 54.5% |
| W80_k2.0_K0.0 | rejected | - | - | - | - | - | -3.4% | 52.4% |
| W80_k2.0_K0.2 | rejected | - | - | - | - | - | 7.4% | 51.8% |
| W80_k2.5_K0.0 | rejected | - | - | - | - | - | 29.3% | 51.4% |
| W80_k2.5_K0.2 | rejected | - | - | - | - | - | 27.5% | 48.3% |
| W168_k1.6_K0.0 | rejected | - | - | - | - | - | -25.2% | 58.1% |
| W168_k1.6_K0.2 | rejected | - | - | - | - | - | -25.9% | 57.5% |
| W168_k2.0_K0.0 | rejected | - | - | - | - | - | -14.8% | 51.2% |
| W168_k2.0_K0.2 | rejected | - | - | - | - | - | -3.8% | 50.4% |
| W168_k2.5_K0.0 | rejected | - | - | - | - | - | 24.6% | 51.1% |
| W168_k2.5_K0.2 | rejected | - | - | - | - | - | 28.0% | 48.9% |
| W336_k1.6_K0.0 | rejected | - | - | - | - | - | -19.3% | 52.2% |
| W336_k1.6_K0.2 | rejected | - | - | - | - | - | -13.3% | 52.0% |
| W336_k2.0_K0.0 | rejected | - | - | - | - | - | -9.9% | 51.6% |
| W336_k2.0_K0.2 | rejected | - | - | - | - | - | 4.3% | 50.2% |
| W336_k2.5_K0.0 | rejected | - | - | - | - | - | 18.2% | 49.3% |
| W336_k2.5_K0.2 | rejected | - | - | - | - | - | 22.2% | 47.0% |
| W720_k1.6_K0.0 | rejected | - | - | - | - | - | -10.5% | 53.4% |
| W720_k1.6_K0.2 | rejected | - | - | - | - | - | -6.6% | 53.3% |
| W720_k2.0_K0.0 | rejected | - | - | - | - | - | -0.2% | 51.5% |
| W720_k2.0_K0.2 | rejected | - | - | - | - | - | 8.8% | 50.0% |
| W720_k2.5_K0.0 | rejected | - | - | - | - | - | 16.5% | 49.9% |
| W720_k2.5_K0.2 | rejected | - | - | - | - | - | 31.1% | 47.4% |

Auto-rejected settings: 24 of 24. Reasons (first coin shown per setting):

- W80_k1.6_K0.0: BTCUSDT: equity MDD 54.4% > 30% (+4 more)
- W80_k1.6_K0.2: BTCUSDT: equity MDD 53.8% > 30% (+5 more)
- W80_k2.0_K0.0: BTCUSDT: equity MDD 53.2% > 30% (+5 more)
- W80_k2.0_K0.2: BTCUSDT: equity MDD 53.1% > 30% (+5 more)
- W80_k2.5_K0.0: BTCUSDT: equity MDD 51.3% > 30% (+5 more)
- W80_k2.5_K0.2: BTCUSDT: equity MDD 49.9% > 30% (+5 more)
- W168_k1.6_K0.0: BTCUSDT: equity MDD 55.9% > 30% (+5 more)
- W168_k1.6_K0.2: BTCUSDT: equity MDD 56.7% > 30% (+5 more)
- W168_k2.0_K0.0: BTCUSDT: equity MDD 52.6% > 30% (+5 more)
- W168_k2.0_K0.2: BTCUSDT: equity MDD 52.6% > 30% (+5 more)
- W168_k2.5_K0.0: BTCUSDT: equity MDD 50.9% > 30% (+5 more)
- W168_k2.5_K0.2: BTCUSDT: equity MDD 49.2% > 30% (+5 more)
- W336_k1.6_K0.0: BTCUSDT: equity MDD 50.8% > 30% (+5 more)
- W336_k1.6_K0.2: BTCUSDT: equity MDD 50.1% > 30% (+5 more)
- W336_k2.0_K0.0: BTCUSDT: equity MDD 54.5% > 30% (+5 more)
- W336_k2.0_K0.2: BTCUSDT: equity MDD 53.8% > 30% (+5 more)
- W336_k2.5_K0.0: BTCUSDT: equity MDD 50.7% > 30% (+5 more)
- W336_k2.5_K0.2: BTCUSDT: equity MDD 48.9% > 30% (+5 more)
- W720_k1.6_K0.0: BTCUSDT: equity MDD 50.8% > 30% (+5 more)
- W720_k1.6_K0.2: BTCUSDT: equity MDD 51.1% > 30% (+5 more)
- W720_k2.0_K0.0: BTCUSDT: equity MDD 54.1% > 30% (+6 more)
- W720_k2.0_K0.2: BTCUSDT: equity MDD 53.6% > 30% (+5 more)
- W720_k2.5_K0.0: BTCUSDT: equity MDD 49.3% > 30% (+4 more)
- W720_k2.5_K0.2: BTCUSDT: equity MDD 45.8% > 30% (+5 more)

## Benchmarks on the same OOS windows (1,000 USDT per window, chained)

| coin | hold X return | hold X eqMDD | buy&hold return | buy&hold eqMDD |
|---|---|---|---|---|
| BTCUSDT | 58.4% | 31.8% | 82.6% | 55.3% |
| ETHUSDT | 11.4% | 40.9% | -19.9% | 68.1% |
| BNBUSDT | 32.0% | 37.3% | 33.7% | 61.9% |

Current engine: not rerun on these windows (it needs the local DynamoDB stack and perp data). Reference only: `docs/BACKTEST_RESULTS.md` reports no current-engine variant profitable on average, losing 19-37% over 2021-12 to 2026-12.


## Crash set 2022-05 to 2022-12 (survival test, not used for ranking)

| setting | BTCUSDT return / eqMDD | ETHUSDT return / eqMDD | BNBUSDT return / eqMDD |
|---|---|---|---|
| W80_k1.6_K0.0 | -45.2% / 48.2% | -37.9% / 46.4% | -32.5% / 44.5% |
| W80_k1.6_K0.2 | -41.7% / 44.6% | -35.2% / 43.2% | -32.2% / 42.8% |
| W80_k2.0_K0.0 | -34.2% / 37.1% | -36.4% / 44.6% | -21.4% / 41.0% |
| W80_k2.0_K0.2 | -32.9% / 35.7% | -33.6% / 41.3% | -21.1% / 38.4% |
| W80_k2.5_K0.0 | -38.1% / 40.9% | -42.4% / 57.5% | -26.7% / 37.9% |
| W80_k2.5_K0.2 | -34.4% / 37.1% | -42.0% / 57.2% | -27.7% / 35.9% |
| W168_k1.6_K0.0 | -44.1% / 47.3% | -39.1% / 47.8% | -32.4% / 44.5% |
| W168_k1.6_K0.2 | -41.0% / 44.0% | -36.4% / 44.6% | -32.1% / 42.7% |
| W168_k2.0_K0.0 | -41.4% / 44.4% | -37.1% / 45.5% | -21.0% / 39.7% |
| W168_k2.0_K0.2 | -37.9% / 40.8% | -34.3% / 42.2% | -21.0% / 37.0% |
| W168_k2.5_K0.0 | -38.8% / 41.7% | -47.3% / 61.7% | -18.9% / 37.1% |
| W168_k2.5_K0.2 | -35.1% / 37.8% | -46.0% / 60.3% | -20.2% / 34.2% |
| W336_k1.6_K0.0 | -48.4% / 51.7% | -42.5% / 51.8% | -33.8% / 50.7% |
| W336_k1.6_K0.2 | -46.2% / 49.4% | -40.1% / 49.0% | -33.9% / 50.9% |
| W336_k2.0_K0.0 | -42.7% / 45.7% | -38.0% / 46.5% | -25.3% / 45.6% |
| W336_k2.0_K0.2 | -39.3% / 42.2% | -35.3% / 43.3% | -30.2% / 43.8% |
| W336_k2.5_K0.0 | -39.5% / 42.5% | -35.8% / 43.9% | -33.1% / 41.0% |
| W336_k2.5_K0.2 | -35.8% / 38.6% | -33.1% / 40.7% | -33.0% / 40.6% |
| W720_k1.6_K0.0 | -56.4% / 60.0% | -56.0% / 67.5% | -31.3% / 51.5% |
| W720_k1.6_K0.2 | -56.4% / 59.9% | -56.2% / 67.7% | -32.3% / 51.7% |
| W720_k2.0_K0.0 | -51.8% / 55.1% | -45.2% / 54.9% | -34.1% / 51.1% |
| W720_k2.0_K0.2 | -50.3% / 53.6% | -43.1% / 52.5% | -34.2% / 51.3% |
| W720_k2.5_K0.0 | -42.6% / 45.7% | -39.1% / 47.8% | -29.6% / 45.7% |
| W720_k2.5_K0.2 | -39.3% / 42.2% | -36.4% / 44.6% | -30.5% / 43.9% |

## Asset screening (manual Category 1)

| coin | annual vol | listing age (y) | mean 24h quote volume |
|---|---|---|---|
| BTCUSDT | 52% | 4.3 | 2.32e+09 |
| ETHUSDT | 69% | 4.3 | 1.15e+09 |
| BNBUSDT | 57% | 4.0 | 2.05e+08 |
