# harvester-v2-1-calibration-B: candidate sweep (Tier B, calibration, v2.1)

PLAN commit `0fae511fff`. Survivorship bias: the Tier B list was fixed in 2026 from coins that are in today's top 10 by market cap; coins that failed are absent. Data reuse: the 2021-11 → 2026-12 span (BTC, ETH, BNB) was used by earlier studies; SUI is scored from its listing plus 100 days. Results are calibration or hold-out figures of a backtest, not estimates of live performance.

**Selection** (GO on every coin, then mean yield, 0.5 pp band → lower mean MDD): **none eligible: this tier is NO-GO and its hold-outs are not run.**

## Candidates: gates and failure modes

| candidate | coin | verdict | MDD | yield | integrity | months ≥ 75% (active, positive) | stress yield / MDD | WAIT | below floor | lots held (unrealized) | gap-fill losses | cycles / sell-outs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B_step0.025_K0.0 | ETHUSDT | NO-GO `✓✗✓✓✗` | 16.8% | 3.37% | 1.073 | 100% (61, 61) | 3.24% / 16.9% | 3% | 1725 h (4%) | 24 (-1320) | 0.0 | 16 / 3 |
| B_step0.025_K0.0 | BNBUSDT | NO-GO `✓✗✓✓✗` | 9.5% | 3.01% | 1.061 | 98% (62, 61) | 2.92% / 9.6% | 5% | 0 h (0%) | 23 (-1224) | 0.0 | 31 / 9 |
| B_step0.025_K0.5 | ETHUSDT | NO-GO `✓✗✓✓✗` | 16.5% | 3.32% | 1.076 | 100% (61, 61) | 3.19% / 16.6% | 3% | 1725 h (4%) | 24 (-1262) | 0.0 | 16 / 3 |
| B_step0.025_K0.5 | BNBUSDT | NO-GO `✓✗✓✓✗` | 9.1% | 2.89% | 1.060 | 98% (62, 61) | 2.73% / 9.2% | 5% | 0 h (0%) | 23 (-1164) | 0.0 | 29 / 9 |
| B_step0.04_K0.0 | ETHUSDT | NO-GO `✓✗✓✓✗` | 16.8% | 3.45% | 1.081 | 100% (61, 61) | 3.44% / 16.8% | 1% | 1725 h (4%) | 24 (-1334) | 0.0 | 8 / 1 |
| B_step0.04_K0.0 | BNBUSDT | NO-GO `✓✗✓✓✗` | 9.6% | 3.07% | 1.066 | 95% (62, 59) | 3.00% / 9.7% | 4% | 0 h (0%) | 23 (-1226) | 0.0 | 21 / 5 |
| B_step0.04_K0.5 | ETHUSDT | NO-GO `✓✗✓✓✗` | 16.4% | 3.49% | 1.090 | 100% (62, 62) | 3.42% / 16.4% | 1% | 1725 h (4%) | 24 (-1277) | 0.0 | 7 / 1 |
| B_step0.04_K0.5 | BNBUSDT | NO-GO `✓✗✓✓✗` | 9.2% | 2.97% | 1.066 | 95% (62, 59) | 2.90% / 9.2% | 4% | 0 h (0%) | 23 (-1165) | 0.0 | 21 / 5 |
| B_step0.055_K0.0 | ETHUSDT | NO-GO `✓✗✓✓✗` | 17.2% | 3.48% | 1.086 | 97% (61, 59) | 3.47% / 17.2% | 1% | 1725 h (4%) | 24 (-1339) | 0.0 | 6 / 0 |
| B_step0.055_K0.0 | BNBUSDT | NO-GO `✓✗✓✓✗` | 9.8% | 3.14% | 1.072 | 95% (62, 59) | 3.09% / 10.6% | 4% | 0 h (0%) | 23 (-1229) | 0.0 | 20 / 4 |
| B_step0.055_K0.5 | ETHUSDT | NO-GO `✓✗✓✓✗` | 16.9% | 3.47% | 1.091 | 97% (61, 59) | 3.46% / 16.9% | 1% | 1725 h (4%) | 24 (-1280) | 0.0 | 6 / 0 |
| B_step0.055_K0.5 | BNBUSDT | NO-GO `✓✗✓✓✗` | 9.4% | 3.03% | 1.072 | 95% (62, 59) | 3.00% / 10.1% | 3% | 0 h (0%) | 23 (-1169) | 0.0 | 20 / 4 |

## Recycler and sinking fund (1× run)

| candidate | coin | recycler hours | recycler closes | recycler realized | share of wallet inflow | unlocks | deficit paid | unamortized |
|---|---|---|---|---|---|---|---|---|
| B_step0.025_K0.0 | ETHUSDT | 1119 | 39 | 131.6 | 6.1% | 12 | 93.4 | 0.0 |
| B_step0.025_K0.0 | BNBUSDT | 0 | 0 | 0.0 | 0.0% | 21 | 80.9 | 0.0 |
| B_step0.025_K0.5 | ETHUSDT | 1119 | 39 | 131.5 | 6.2% | 12 | 93.6 | 0.0 |
| B_step0.025_K0.5 | BNBUSDT | 0 | 0 | 0.0 | 0.0% | 19 | 72.6 | 0.0 |
| B_step0.04_K0.0 | ETHUSDT | 1421 | 29 | 147.1 | 6.7% | 6 | 46.5 | 0.0 |
| B_step0.04_K0.0 | BNBUSDT | 0 | 0 | 0.0 | 0.0% | 15 | 63.9 | 0.0 |
| B_step0.04_K0.5 | ETHUSDT | 1421 | 29 | 147.3 | 6.6% | 5 | 38.6 | 0.0 |
| B_step0.04_K0.5 | BNBUSDT | 0 | 0 | 0.0 | 0.0% | 15 | 62.3 | 0.0 |
| B_step0.055_K0.0 | ETHUSDT | 1476 | 26 | 179.7 | 8.1% | 5 | 10.7 | 0.0 |
| B_step0.055_K0.0 | BNBUSDT | 0 | 0 | 0.0 | 0.0% | 15 | 40.6 | 0.0 |
| B_step0.055_K0.5 | ETHUSDT | 1476 | 26 | 179.7 | 8.1% | 5 | 10.7 | 0.0 |
| B_step0.055_K0.5 | BNBUSDT | 0 | 0 | 0.0 | 0.0% | 15 | 39.2 | 0.0 |

Gate flags in order: MDD ≤ 25%, yield ≥ 5%, integrity ≥ 1.00, months ≥ 75%, 1.5× stress (yield ≥ 4%, MDD ≤ 25%).

## Benchmarks (informational, same scored bars, 10,000 USDT)

| coin | hold X_init return / MDD | hold ceiling return / MDD | buy&hold return / MDD |
|---|---|---|---|
| ETHUSDT | -5.2% / 7.2% | -25.9% / 34.7% | -64.9% / 81.0% |
| BNBUSDT | -1.9% / 11.9% | -9.4% / 42.8% | -23.5% / 71.2% |

## Run checks

runs 24 (candidates × coins × 2 costs), errors 0, max |cashflow_gap| 6.8e-11 USDT, entry before scoring: none → PASS

