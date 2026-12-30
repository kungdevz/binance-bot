# Trend v2 (weekly dual-momentum rotation): one-shot study SUMMARY

Run-set hash `9744ddb1f9688e839672a2304e218e24b99f19e4606616f2217d72d59a8980d5`; PLAN commit `bbd338e176d4fe19564a07d47dc80d23723b361f`; forced rerun: False.

## Verdict: **NO-GO** (0/3 decisive cohorts passed)
GO iff the decisive cohorts U1, C1 and C2 each pass all 5 hard gates (r_earn 0.0, base cost 1.0x and stress cost 1.5x) and every run of the whole run set finished with 0 errors, 0 conservation gaps above 1e-9 and 0 fills before its score_from. A1 and F1 are reported with the same gate flags and do not decide. The report shows X/3 decisive cohorts passed.
- Decisive C1: fail
- Decisive C2: fail
- Decisive U1: fail
- U1: failed gates G1, G2, G3, G4
- C1: failed gates G1
- C2: failed gates G1, G2, G3, G4

## Gates (r_earn 0.0, 1.0x base and 1.5x stress)
| Cohort | Decisive | G1 MDD | G2 I_op | G3 CAGR | G4 Calmar/PF | G5 Conservation | Result |
|---|---|---|---|---|---|---|---|
| A1 | no | FAIL | FAIL | FAIL | FAIL | pass | NO-GO |
| C1 | yes | FAIL | pass | pass | pass | pass | NO-GO |
| C2 | yes | FAIL | FAIL | FAIL | FAIL | pass | NO-GO |
| F1 | no | pass | FAIL | FAIL | FAIL | pass | NO-GO |
| U1 | yes | FAIL | FAIL | FAIL | FAIL | pass | NO-GO |

## Metrics per run
| Run | Score from | CAGR | MDD | I_op min / end | Calmar | PF | Cycles | Wallet end | Wallet yield p.a. | B&H CAGR / MDD | Skipped orders |
|---|---|---|---|---|---|---|---|---|---|---|---|
| U1:x1.0 | 2021-11-23 | -5.0% | 36.0% | 0.651 / 0.758 | -0.14 | 0.85 | 156 | 119 | 0.2% | -20.8% / 81.6% | 0 |
| U1:x1.5 | 2021-11-23 | -5.6% | 36.7% | 0.644 / 0.745 | -0.15 | 0.83 | 156 | 0 | 0.0% | -20.8% / 81.6% | 0 |
| C1:x1.0 | 2017-11-27 | 37.7% | 24.9% | 0.880 / 2.786 | 1.51 | 2.81 | 100 | 7934 | 19.9% | 222.9% / 84.3% | 0 |
| C1:x1.5 | 2017-11-27 | 37.0% | 25.0% | 0.877 / 2.730 | 1.48 | 2.77 | 100 | 7789 | 19.5% | 222.9% / 84.3% | 0 |
| C2:x1.0 | 2021-11-23 | 0.1% | 30.4% | 0.719 / 0.885 | 0.00 | 1.01 | 122 | 1221 | 2.4% | -11.1% / 77.3% | 0 |
| C2:x1.5 | 2021-11-23 | -0.7% | 30.8% | 0.715 / 0.869 | -0.02 | 0.97 | 122 | 985 | 1.9% | -11.1% / 77.3% | 0 |
| A1:x1.0 | 2021-11-23 | 3.7% | 33.8% | 0.685 / 0.981 | 0.11 | 1.11 | 179 | 2227 | 4.4% | -16.4% / 78.3% | 0 |
| A1:x1.5 | 2021-11-23 | 2.8% | 34.9% | 0.673 / 0.938 | 0.08 | 1.08 | 179 | 2135 | 4.2% | -16.4% / 78.3% | 0 |
| F1:x1.0 | 2025-12-22 | -1.1% | 18.2% | 0.915 / 0.924 | -0.06 | 0.97 | 30 | 657 | 6.6% | -40.5% / 55.6% | 0 |
| F1:x1.5 | 2025-12-22 | -1.9% | 18.3% | 0.908 / 0.916 | -0.10 | 0.95 | 30 | 648 | 6.5% | -40.5% / 55.6% | 0 |

## Cycles per coin (1.0x)
| Cohort | Coin | Cycles | Wins | Net PnL (USDT) |
|---|---|---|---|---|
| U1 | AAVEUSDT | 31 | 11 | -1523 |
| U1 | AVAXUSDT | 15 | 7 | -180 |
| U1 | LINKUSDT | 21 | 6 | -1151 |
| U1 | NEARUSDT | 26 | 9 | -448 |
| U1 | SUIUSDT | 15 | 3 | 654 |
| U1 | UNIUSDT | 22 | 9 | -439 |
| U1 | XRPUSDT | 26 | 11 | 790 |
| C1 | BNBUSDT | 31 | 14 | 6287 |
| C1 | BTCUSDT | 35 | 19 | 9136 |
| C1 | ETHUSDT | 34 | 19 | 10370 |
| C2 | BNBUSDT | 34 | 10 | -854 |
| C2 | BTCUSDT | 28 | 13 | 2039 |
| C2 | ETHUSDT | 33 | 10 | -517 |
| C2 | SOLUSDT | 27 | 8 | -594 |
| A1 | AAVEUSDT | 17 | 6 | -673 |
| A1 | AVAXUSDT | 10 | 3 | -855 |
| A1 | BNBUSDT | 23 | 8 | 100 |
| A1 | BTCUSDT | 19 | 8 | 2060 |
| A1 | ETHUSDT | 21 | 7 | -1298 |
| A1 | LINKUSDT | 13 | 6 | 403 |
| A1 | NEARUSDT | 14 | 6 | 256 |
| A1 | SOLUSDT | 20 | 6 | 368 |
| A1 | SUIUSDT | 11 | 4 | 1351 |
| A1 | UNIUSDT | 10 | 3 | -1043 |
| A1 | XRPUSDT | 21 | 11 | 1370 |
| F1 | AAVEUSDT | 4 | 1 | -438 |
| F1 | BNBUSDT | 3 | 1 | -143 |
| F1 | BTCUSDT | 2 | 0 | -143 |
| F1 | ETHUSDT | 1 | 1 | 53 |
| F1 | LINKUSDT | 3 | 2 | 437 |
| F1 | NEARUSDT | 8 | 4 | 638 |
| F1 | SOLUSDT | 3 | 2 | 215 |
| F1 | SUIUSDT | 1 | 0 | -230 |
| F1 | UNIUSDT | 5 | 2 | -497 |

## Exit reasons (1.0x)
- U1: full_exit 48, gap_stop 1, intrabar_stop 107
- C1: full_exit 30, intrabar_stop 70
- C2: full_exit 47, intrabar_stop 75
- A1: full_exit 76, intrabar_stop 103
- F1: full_exit 12, intrabar_stop 18

Disclosure: all files were loaded before in archived `regime_v3` runs; C1 and C2 also in `trend_v1`; U1 (7 coins) has zero prior exposure to any trend-following strategy; zero parameter sweeps. F1 is a forward slice by date only.
