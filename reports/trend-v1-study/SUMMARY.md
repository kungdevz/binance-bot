# Trend-Following Bot v1: one-shot study SUMMARY

Run-set hash `34686a63a890c4ab2966b7c585955ace616b124b279d25c0057de503d995489f`; PLAN commit `bae42f0c75e6adb323551efb9e795f1704f2a244`; forced rerun: True.

## Verdict: **NO-GO**
GO iff the decisive cohorts P1 and P2 each pass all 5 hard gates (r_earn 0.0, base cost 1.0x and stress cost 1.5x) and every run of the whole run set finished with 0 errors, 0 conservation gaps above 1e-9 and 0 trades before its score_from. P3, S1 and S2 are reported with the same gate flags and do not decide.
- Decisive P1: fail
- Decisive P2: fail
- P1: failed gates g3_cagr
- P2: failed gates g3_cagr, g4_calmar_pf

## Gates (r_earn 0.0, 1.0x base and 1.5x stress)
| Item | Decisive | MDD | I_op | CAGR | Calmar/PF | Conservation | GO |
|---|---|---|---|---|---|---|---|
| P1 | yes | pass | pass | FAIL | pass | pass | NO-GO |
| P2 | yes | pass | pass | FAIL | FAIL | pass | NO-GO |
| P3 | no | pass | pass | FAIL | FAIL | pass | NO-GO |
| S1:BNBUSDT | no | pass | pass | FAIL | pass | pass | NO-GO |
| S1:BTCUSDT | no | pass | pass | FAIL | pass | pass | NO-GO |
| S1:ETHUSDT | no | pass | pass | FAIL | FAIL | pass | NO-GO |
| S2:BNBUSDT | no | pass | pass | FAIL | FAIL | pass | NO-GO |
| S2:BTCUSDT | no | pass | pass | FAIL | FAIL | pass | NO-GO |
| S2:ETHUSDT | no | pass | pass | FAIL | FAIL | pass | NO-GO |
| S2:SOLUSDT | no | pass | pass | FAIL | FAIL | pass | NO-GO |

## Metrics per run
| Run | Score from | CAGR | MDD | I_op min / end | Calmar | PF | Trades | Win | Time in mkt | Wallet end | B&H CAGR / MDD | Skips |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P1:e0.000:x1.0 | 2018-03-10 | 13.3% | 6.6% | 0.955 / 1.404 | 2.01 | 4.55 | 62 | 52% | 39% | 5479 | 144.6% / 76.5% | 0 |
| P1:e0.000:x1.5 | 2018-03-10 | 13.1% | 6.6% | 0.955 / 1.397 | 1.97 | 4.47 | 62 | 52% | 39% | 5452 | 144.6% / 76.5% | 0 |
| P2:e0.000:x1.0 | 2021-12-13 | 4.2% | 7.5% | 0.956 / 1.179 | 0.56 | 1.83 | 87 | 40% | 33% | 1968 | -9.9% / 74.7% | 0 |
| P2:e0.000:x1.5 | 2021-12-13 | 4.0% | 7.6% | 0.955 / 1.170 | 0.52 | 1.78 | 87 | 40% | 33% | 1904 | -9.9% / 74.7% | 0 |
| P3:e0.000:x1.0 | 2025-12-22 | 2.5% | 5.2% | 0.983 / 1.025 | 0.49 | 1.72 | 11 | 45% | 22% | 0 | -50.5% / 59.9% | 0 |
| P3:e0.000:x1.5 | 2025-12-22 | 2.4% | 5.2% | 0.982 / 1.024 | 0.45 | 1.67 | 11 | 45% | 22% | 0 | -50.5% / 59.9% | 0 |
| S1:BTCUSDT:e0.000:x1.0 | 2017-12-17 | 3.7% | 2.7% | 0.979 / 1.109 | 1.40 | 3.49 | 20 | 50% | 20% | 466 | 32.9% / 83.9% | 0 |
| S1:BTCUSDT:e0.000:x1.5 | 2017-12-17 | 3.7% | 2.7% | 0.979 / 1.107 | 1.37 | 3.43 | 20 | 50% | 20% | 464 | 32.9% / 83.9% | 0 |
| S1:ETHUSDT:e0.000:x1.0 | 2017-12-17 | 2.9% | 3.8% | 0.965 / 1.106 | 0.76 | 3.87 | 21 | 62% | 24% | 129 | 59.3% / 94.3% | 0 |
| S1:ETHUSDT:e0.000:x1.5 | 2017-12-17 | 2.9% | 3.8% | 0.965 / 1.105 | 0.75 | 3.80 | 21 | 62% | 24% | 122 | 59.3% / 94.3% | 0 |
| S1:BNBUSDT:e0.000:x1.0 | 2018-03-10 | 5.7% | 4.7% | 0.973 / 1.128 | 1.21 | 4.34 | 24 | 38% | 26% | 994 | 215.1% / 80.5% | 0 |
| S1:BNBUSDT:e0.000:x1.5 | 2018-03-10 | 5.6% | 4.7% | 0.973 / 1.127 | 1.20 | 4.27 | 24 | 38% | 26% | 992 | 215.1% / 80.5% | 0 |
| S2:BTCUSDT:e0.000:x1.0 | 2021-12-13 | 2.0% | 3.1% | 0.993 / 1.068 | 0.64 | 3.47 | 20 | 50% | 22% | 361 | -2.1% / 69.8% | 0 |
| S2:BTCUSDT:e0.000:x1.5 | 2021-12-13 | 1.9% | 3.2% | 0.993 / 1.066 | 0.61 | 3.34 | 20 | 50% | 22% | 360 | -2.1% / 69.8% | 0 |
| S2:ETHUSDT:e0.000:x1.0 | 2021-12-13 | 0.6% | 3.1% | 0.979 / 1.032 | 0.21 | 1.46 | 21 | 43% | 19% | 0 | -18.4% / 78.1% | 0 |
| S2:ETHUSDT:e0.000:x1.5 | 2021-12-13 | 0.6% | 3.1% | 0.979 / 1.030 | 0.19 | 1.42 | 21 | 43% | 19% | 0 | -18.4% / 78.1% | 0 |
| S2:BNBUSDT:e0.000:x1.0 | 2021-12-13 | 0.9% | 4.8% | 0.980 / 1.047 | 0.19 | 1.66 | 23 | 39% | 17% | 0 | -5.0% / 69.8% | 0 |
| S2:BNBUSDT:e0.000:x1.5 | 2021-12-13 | 0.9% | 4.9% | 0.979 / 1.045 | 0.18 | 1.60 | 23 | 39% | 17% | 0 | -5.0% / 69.8% | 0 |
| S2:SOLUSDT:e0.000:x1.0 | 2021-12-13 | 0.7% | 4.0% | 0.962 / 1.019 | 0.18 | 1.50 | 23 | 30% | 17% | 184 | -19.5% / 95.9% | 0 |
| S2:SOLUSDT:e0.000:x1.5 | 2021-12-13 | 0.7% | 4.0% | 0.962 / 1.017 | 0.17 | 1.47 | 23 | 30% | 17% | 184 | -19.5% / 95.9% | 0 |

## Trades per coin (r_earn 0.0, 1.0x)
| Item | Coin | Trades | Wins | Net PnL (USDT) |
|---|---|---|---|---|
| P1 | BNBUSDT | 24 | 9 | 7957 |
| P1 | BTCUSDT | 19 | 10 | 5156 |
| P1 | ETHUSDT | 19 | 13 | 4475 |
| P2 | BNBUSDT | 23 | 9 | 2098 |
| P2 | BTCUSDT | 20 | 10 | 4162 |
| P2 | ETHUSDT | 21 | 9 | 1356 |
| P2 | SOLUSDT | 23 | 7 | 1500 |
| P3 | BNBUSDT | 3 | 1 | 338 |
| P3 | BTCUSDT | 3 | 2 | 404 |
| P3 | ETHUSDT | 2 | 1 | 70 |
| P3 | SOLUSDT | 3 | 1 | 196 |
| S1:BTCUSDT | BTCUSDT | 20 | 10 | 1556 |
| S1:ETHUSDT | ETHUSDT | 21 | 13 | 1192 |
| S1:BNBUSDT | BNBUSDT | 24 | 9 | 2278 |
| S2:BTCUSDT | BTCUSDT | 20 | 10 | 1046 |
| S2:ETHUSDT | ETHUSDT | 21 | 9 | 324 |
| S2:BNBUSDT | BNBUSDT | 23 | 9 | 474 |
| S2:SOLUSDT | SOLUSDT | 23 | 7 | 371 |

Disclosure: all files were loaded before in the archived `regime-v3` hold-out run and 2021-2025 data in earlier grid studies; `trend_v1` is a different architecture with zero parameter sweeps, but none of its windows is unseen. P3 is a forward slice by date only.
