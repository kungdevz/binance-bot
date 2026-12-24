# harvester-calibration-B: candidate sweep (Tier B, calibration)

PLAN commit `bb90066b38`. Survivorship bias: the Tier B list was fixed in 2026 from coins that are in today's top 10 by market cap; coins that failed are absent. Data reuse: the 2021-11 → 2026-12 span (BTC, ETH, BNB) was used by earlier studies; SUI is scored from its listing plus 100 days. Results are calibration or hold-out figures of a backtest, not estimates of live performance.

**Selection** (GO on every coin, then mean yield, 0.5 pp band → lower mean MDD): **none eligible: this tier is NO-GO and its hold-outs are not run.**

## Candidates: gates and failure modes

| candidate | coin | verdict | MDD | yield | integrity | months ≥ 75% (active, positive) | stress yield / MDD | WAIT | below floor | lots held (unrealized) | gap-fill losses | cycles / sell-outs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B_step0.025_K0.0 | ETHUSDT | NO-GO `✓✗✓✗✗` | 23.4% | 4.47% | 1.099 | 65% (62, 40) | 4.29% / 23.5% | 0% | 20082 h (45%) | 14 (-1848) | 0.0 | 3 / 2 |
| B_step0.025_K0.0 | BNBUSDT | NO-GO `✓✗✓✓✗` | 13.4% | 5.12% | 1.165 | 85% (62, 53) | 4.95% / 13.5% | 1% | 12510 h (28%) | 13 (-1604) | 0.0 | 9 / 8 |
| B_step0.025_K0.5 | ETHUSDT | NO-GO `✓✗✓✗✗` | 23.2% | 4.58% | 1.110 | 65% (62, 40) | 4.39% / 23.3% | 0% | 20082 h (45%) | 14 (-1811) | 0.0 | 3 / 2 |
| B_step0.025_K0.5 | BNBUSDT | NO-GO `✓✗✓✓✗` | 13.0% | 5.13% | 1.170 | 85% (62, 53) | 4.96% / 13.1% | 1% | 12510 h (28%) | 13 (-1561) | 0.0 | 9 / 8 |
| B_step0.04_K0.0 | ETHUSDT | NO-GO `✓✗✓✗✗` | 20.8% | 4.24% | 1.113 | 65% (62, 40) | 4.11% / 20.9% | 0% | 19421 h (44%) | 13 (-1564) | 0.0 | 1 / 0 |
| B_step0.04_K0.0 | BNBUSDT | NO-GO `✓✗✓✓✗` | 14.6% | 4.85% | 1.121 | 81% (62, 50) | 4.75% / 14.7% | 1% | 12132 h (27%) | 15 (-1868) | 0.0 | 5 / 4 |
| B_step0.04_K0.5 | ETHUSDT | NO-GO `✓✗✓✗✗` | 20.6% | 4.32% | 1.122 | 65% (62, 40) | 4.19% / 20.7% | 0% | 19421 h (44%) | 13 (-1525) | 0.0 | 1 / 0 |
| B_step0.04_K0.5 | BNBUSDT | NO-GO `✓✗✓✓✗` | 14.2% | 4.84% | 1.125 | 81% (62, 50) | 4.74% / 14.4% | 1% | 12132 h (27%) | 15 (-1826) | 0.0 | 5 / 4 |
| B_step0.055_K0.0 | ETHUSDT | NO-GO `✓✗✓✗✗` | 22.2% | 4.59% | 1.122 | 65% (62, 40) | 4.46% / 22.4% | 0% | 19421 h (44%) | 14 (-1694) | 0.0 | 1 / 0 |
| B_step0.055_K0.0 | BNBUSDT | NO-GO `✓✗✓✓✗` | 15.6% | 4.69% | 1.111 | 76% (62, 47) | 4.63% / 15.7% | 1% | 12132 h (27%) | 15 (-1867) | 0.0 | 4 / 3 |
| B_step0.055_K0.5 | ETHUSDT | NO-GO `✓✗✓✗✗` | 22.0% | 4.69% | 1.132 | 65% (62, 40) | 4.55% / 22.2% | 0% | 19421 h (44%) | 14 (-1655) | 0.0 | 1 / 0 |
| B_step0.055_K0.5 | BNBUSDT | NO-GO `✓✗✓✓✗` | 15.3% | 4.65% | 1.113 | 76% (62, 47) | 4.59% / 15.3% | 1% | 12132 h (27%) | 15 (-1826) | 0.0 | 4 / 3 |

Gate flags in order: MDD ≤ 25%, yield ≥ 8%, integrity ≥ 1.00, months ≥ 75%, 1.5× stress.

## Benchmarks (informational, same scored bars, 10,000 USDT)

| coin | hold X_init return / MDD | hold ceiling return / MDD | buy&hold return / MDD |
|---|---|---|---|
| ETHUSDT | -6.5% / 9.0% | -25.9% / 34.7% | -64.9% / 81.0% |
| BNBUSDT | -2.3% / 14.6% | -9.4% / 42.8% | -23.5% / 71.2% |

## Run checks

runs 24 (candidates × coins × 2 costs), errors 0, max |cashflow_gap| 5.0e-11 USDT, entry before scoring: none → PASS

