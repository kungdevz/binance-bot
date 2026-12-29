# barbell-portfolio-v1: Sleeve A (Pyramid, BTCUSDT) + Sleeve B (Harvester v2.1, BTC/ETH/BNB), continuous, 100,000 USDT

PLAN commit `704d95aa2c` (committed before this run). **Post-hoc verification on the seen span 2021-11-22 -> 2025-12-15**: Study 3, the no-hedge ablation and the harvester calibrations were read before this plan, so every number is a calibration result, not a forecast. No hold-out file was opened (2017-2021, 8 unseen Tier B altcoins, 2025-12-22 -> 2026-12-22); rows of the calibration files after the end date are dropped at load.

Continuous capital with realistic notional sizing (40,000 / 20,000 USDT per engine) differs on purpose from Study 3's 2-month 1,000 USDT reset windows.

## Verdict: **NO-GO**

| gate | threshold | result |
|---|---|---|
| g1_mdd | combined equity MDD <= 25% | FAIL |
| g2_operating | operating ratio >= 0.75 throughout and final integrity >= 1.00 | FAIL |
| g3_yield | annualized wallet yield >= 6.0% at earn_apr 0.00 and 0.035 | FAIL |
| g4_consistency | >= 80% of active months with positive net wallet inflow | PASS |
| g5_stress | 1.5x fee + slippage: yield >= 4.5% and MDD <= 25% | FAIL |

Run checks: max |cashflow_gap| over all sleeves 1.4e-10 USDT.

## Portfolio

| run | earn_apr | wallet total | yield | MDD (combined) | MDD (operating) | min op ratio | integrity | active months | positive | consistency | earn interest |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1.0x | 0.000 | 8,630 | 2.12% | 31.5% | 33.3% | 0.674 | 1.219 | 50 | 50 | 100% | 0 |
| 1.0x | 0.035 | 13,611 | 3.35% | 30.9% | 33.3% | 0.674 | 1.269 | 50 | 50 | 100% | 4,981 |
| 1.5x | 0.000 | 8,373 | 2.06% | 31.6% | 33.4% | 0.674 | 1.214 | 50 | 50 | 100% | 0 |
| 1.5x | 0.035 | 13,353 | 3.28% | 31.0% | 33.4% | 0.674 | 1.264 | 50 | 50 | 100% | 4,981 |
| 1.0x, earn also on Sleeve A 6,000 idle (info only) | 0.035 | 14,465 | 3.56% | 30.7% | 33.3% | 0.674 | 1.278 | 50 | 50 | 100% | 5,834 |
| 1.5x, earn also on Sleeve A 6,000 idle (info only) | 0.035 | 14,207 | 3.49% | 30.8% | 33.4% | 0.674 | 1.273 | 50 | 50 | 100% | 5,834 |

Earn base (primary) = Sleeve B safety buffer, mean 35,000 USDT. Min operating ratio at 2022-06-18 20:00:00; MDD trough at 2022-06-18 20:00:00.

## Per sleeve (1.0x, earn_apr 0.00)

| sleeve | capital | wallet | wallet yield | MDD (own combined) | min op ratio | integrity | active share | cashflow gap |
|---|---|---|---|---|---|---|---|---|
| A:BTCUSDT | 40,000 | 289 | 0.18% | 60.5% | 0.398 | 1.341 | 98% | -3.5e-11 |
| B:BNBUSDT | 20,000 | 2,732 | 3.36% | 9.0% | 0.889 | 1.133 | 96% | -1.4e-10 |
| B:BTCUSDT | 20,000 | 2,604 | 3.20% | 17.6% | 0.792 | 1.134 | 96% | -1.1e-11 |
| B:ETHUSDT | 20,000 | 3,006 | 3.70% | 16.4% | 0.812 | 1.149 | 99% | 1.2e-10 |

## Per sleeve (1.5x, earn_apr 0.00)

| sleeve | capital | wallet | wallet yield | MDD (own combined) | min op ratio | integrity | active share | cashflow gap |
|---|---|---|---|---|---|---|---|---|
| A:BTCUSDT | 40,000 | 268 | 0.16% | 60.6% | 0.398 | 1.335 | 98% | 1.8e-11 |
| B:BNBUSDT | 20,000 | 2,664 | 3.28% | 9.1% | 0.888 | 1.130 | 96% | 5.2e-11 |
| B:BTCUSDT | 20,000 | 2,499 | 3.07% | 17.8% | 0.791 | 1.127 | 96% | 9.9e-11 |
| B:ETHUSDT | 20,000 | 2,942 | 3.62% | 16.4% | 0.812 | 1.145 | 99% | -4.5e-12 |

## Sleeve A details (1.0x)

hours by phase {'S0': 13, 'GRID': 35025, 'FROZEN': 576, 'EXITED': 0, 'SUB': 0}; upper resets 3, lower resets 10, returns 10, sales 71, fees 221, hedge opened: False.

## Sleeve B details (1.0x)

| coin | cycles | sell-outs | unlocks | closes | lots held at end |
|---|---|---|---|---|---|
| B:BNBUSDT | 21 | 5 | 15 | 348 | 10 |
| B:BTCUSDT | 17 | 6 | 10 | 518 | 11 |
| B:ETHUSDT | 7 | 1 | 5 | 451 | 11 |
