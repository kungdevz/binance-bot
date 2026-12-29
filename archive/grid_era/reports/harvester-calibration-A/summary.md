# harvester-calibration-A: candidate sweep (Tier A, calibration)

PLAN commit `bb90066b38`. Survivorship bias: the Tier B list was fixed in 2026 from coins that are in today's top 10 by market cap; coins that failed are absent. Data reuse: the 2021-11 → 2026-12 span (BTC, ETH, BNB) was used by earlier studies; SUI is scored from its listing plus 100 days. Results are calibration or hold-out figures of a backtest, not estimates of live performance.

**Selection** (GO on every coin, then mean yield, 0.5 pp band → lower mean MDD): **none eligible: this tier is NO-GO and its hold-outs are not run.**

## Candidates: gates and failure modes

| candidate | coin | verdict | MDD | yield | integrity | months ≥ 75% (active, positive) | stress yield / MDD | WAIT | below floor | lots held (unrealized) | gap-fill losses | cycles / sell-outs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A_step0.015_K0.0 | BTCUSDT | NO-GO `✗✗✗✗✗` | 32.8% | 5.16% | 0.997 | 63% (62, 39) | 4.81% / 33.0% | 3% | 20251 h (45%) | 19 (-3310) | 0.0 | 9 / 8 |
| A_step0.015_K0.5 | BTCUSDT | NO-GO `✗✗✗✗✗` | 32.5% | 5.11% | 0.998 | 63% (62, 39) | 4.76% / 32.7% | 3% | 20251 h (45%) | 19 (-3272) | 0.0 | 9 / 8 |
| A_step0.025_K0.0 | BTCUSDT | NO-GO `✗✗✓✗✗` | 34.7% | 5.81% | 1.088 | 65% (62, 40) | 5.59% / 34.8% | 2% | 18889 h (42%) | 17 (-2811) | 0.0 | 6 / 5 |
| A_step0.025_K0.5 | BTCUSDT | NO-GO `✗✗✓✗✗` | 34.4% | 5.75% | 1.088 | 65% (62, 40) | 5.53% / 34.4% | 2% | 18889 h (42%) | 17 (-2772) | 0.0 | 6 / 5 |
| A_step0.035_K0.0 | BTCUSDT | NO-GO `✗✗✓✗✗` | 34.4% | 5.89% | 1.073 | 63% (62, 39) | 5.73% / 34.5% | 1% | 18889 h (42%) | 18 (-3011) | 0.0 | 5 / 4 |
| A_step0.035_K0.5 | BTCUSDT | NO-GO `✗✗✓✗✗` | 34.0% | 5.82% | 1.073 | 63% (62, 39) | 5.66% / 34.1% | 1% | 18889 h (42%) | 18 (-2972) | 0.0 | 5 / 4 |

Gate flags in order: MDD ≤ 25%, yield ≥ 8%, integrity ≥ 1.00, months ≥ 75%, 1.5× stress.

## Benchmarks (informational, same scored bars, 10,000 USDT)

| coin | hold X_init return / MDD | hold ceiling return / MDD | buy&hold return / MDD |
|---|---|---|---|
| BTCUSDT | -3.4% / 18.6% | -13.5% / 51.4% | -22.6% / 73.5% |

## Run checks

runs 12 (candidates × coins × 2 costs), errors 0, max |cashflow_gap| 5.5e-11 USDT, entry before scoring: none → PASS

