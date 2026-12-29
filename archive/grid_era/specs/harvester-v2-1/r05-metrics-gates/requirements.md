# R5 – Metrics and gates v2.1: requirements

Section R5 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. The five gates SHALL be: MDD ≤ 25% (≤ 20% stretch flag); simple annualized cash yield on the base capital ≥ 5.0%; integrity ≥ 1.00; ≥ 75% of active months (≥ 168 ACTIVE hours) with wallet inflow > 0 and at least one active month; under 1.5× costs yield ≥ 4.0% and MDD ≤ 25%.
2. The candidate ranking SHALL be: GO on every calibration asset of the tier, Y* = best mean yield, candidates within 0.5 pp of Y* ordered by lowest mean MDD, then name.
3. v2.0 thresholds (8% / 6%) SHALL remain available for v2.0 configs.
4. Metrics SHALL additionally report recycler activity (hours below the floor with an ARMED or HOLDING slot, recycler closes and their profit share), sinking-fund unlocks and the deficit paid.
