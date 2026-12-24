# R8 – Calibration study: design

Section R8 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Selection rule (user decision 1)
- A candidate is eligible if it passes all 5 gates on the calibration coin(s) (Tier B: on both ETH and BNB).
- Among eligible candidates: highest annualized cash yield (Tier B: mean of ETH and BNB); tie within 0.5 pp → lower MDD.
- If no candidate is eligible for a tier: that tier is NO-GO and its hold-outs are not run.

## Run checks
6 Tier A configs × BTC + 6 Tier B configs × (ETH, BNB), each at 1× and 1.5× costs = 36 runs; 0 errors; gap ≤ 0.01 USDT; no warm-up bar scored.

## Disclosure
The calibration span was used by earlier studies (see R2). No step_pct or K result has been seen yet.
