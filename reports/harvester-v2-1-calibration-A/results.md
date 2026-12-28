# harvester-v2-1-calibration-A: candidate sweep (Tier A, calibration, v2.1)

PLAN commit `0fae511fff`. Survivorship bias: the Tier B list was fixed in 2026 from coins that are in today's top 10 by market cap; coins that failed are absent. Data reuse: the 2021-11 → 2026-12 span (BTC, ETH, BNB) was used by earlier studies; SUI is scored from its listing plus 100 days. Results are calibration or hold-out figures of a backtest, not estimates of live performance.

**Selection** (GO on every coin, then mean yield, 0.5 pp band → lower mean MDD): **none eligible: this tier is NO-GO and its hold-outs are not run.**

## Candidates: gates and failure modes

| candidate | coin | verdict | MDD | yield | integrity | months ≥ 75% (active, positive) | stress yield / MDD | WAIT | below floor | lots held (unrealized) | gap-fill losses | cycles / sell-outs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A_step0.015_K0.0 | BTCUSDT | NO-GO `✓✗✓✓✗` | 16.9% | 3.16% | 1.077 | 98% (62, 61) | 2.91% / 15.9% | 6% | 5031 h (11%) | 26 (-1170) | 0.0 | 30 / 10 |
| A_step0.015_K0.5 | BTCUSDT | NO-GO `✓✗✓✓✗` | 16.5% | 3.07% | 1.077 | 98% (62, 61) | 2.70% / 15.5% | 6% | 5031 h (11%) | 26 (-1113) | 0.0 | 30 / 10 |
| A_step0.025_K0.0 | BTCUSDT | NO-GO `✓✗✓✓✗` | 17.9% | 3.10% | 1.059 | 100% (62, 62) | 2.97% / 18.1% | 4% | 6033 h (14%) | 28 (-1325) | 0.0 | 17 / 6 |
| A_step0.025_K0.5 | BTCUSDT | NO-GO `✓✗✓✓✗` | 17.6% | 3.02% | 1.060 | 100% (62, 62) | 2.89% / 17.8% | 4% | 6033 h (14%) | 28 (-1273) | 0.0 | 17 / 6 |
| A_step0.035_K0.0 | BTCUSDT | NO-GO `✓✗✓✓✗` | 17.8% | 3.14% | 1.051 | 97% (62, 60) | 3.04% / 17.9% | 3% | 6033 h (14%) | 30 (-1457) | 0.0 | 13 / 4 |
| A_step0.035_K0.5 | BTCUSDT | NO-GO `✓✗✓✓✗` | 17.5% | 3.07% | 1.052 | 97% (62, 60) | 2.98% / 17.6% | 3% | 6033 h (14%) | 30 (-1407) | 0.0 | 13 / 4 |

## Recycler and sinking fund (1× run)

| candidate | coin | recycler hours | recycler closes | recycler realized | share of wallet inflow | unlocks | deficit paid | unamortized |
|---|---|---|---|---|---|---|---|---|
| A_step0.015_K0.0 | BTCUSDT | 4382 | 71 | 125.8 | 6.3% | 19 | 63.0 | 0.0 |
| A_step0.015_K0.5 | BTCUSDT | 4382 | 71 | 125.8 | 6.4% | 19 | 62.7 | 0.0 |
| A_step0.025_K0.0 | BTCUSDT | 5600 | 51 | 150.1 | 7.6% | 10 | 49.4 | 0.0 |
| A_step0.025_K0.5 | BTCUSDT | 5600 | 51 | 150.1 | 7.8% | 10 | 47.2 | 0.0 |
| A_step0.035_K0.0 | BTCUSDT | 5658 | 42 | 175.3 | 8.8% | 8 | 30.1 | 0.0 |
| A_step0.035_K0.5 | BTCUSDT | 5658 | 42 | 175.4 | 9.0% | 8 | 30.7 | 0.0 |

Gate flags in order: MDD ≤ 25%, yield ≥ 5%, integrity ≥ 1.00, months ≥ 75%, 1.5× stress (yield ≥ 4%, MDD ≤ 25%).

## Benchmarks (informational, same scored bars, 10,000 USDT)

| coin | hold X_init return / MDD | hold ceiling return / MDD | buy&hold return / MDD |
|---|---|---|---|
| BTCUSDT | -2.3% / 13.0% | -10.2% / 43.0% | -22.6% / 73.5% |

## Run checks

runs 12 (candidates × coins × 2 costs), errors 0, max |cashflow_gap| 8.8e-11 USDT, entry before scoring: none → PASS

