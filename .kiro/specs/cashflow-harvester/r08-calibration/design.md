# R8 – Calibration study: design

Section R8 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Selection rule (user decision 1)
- A candidate is eligible if it passes all 5 gates on the calibration coin(s) (Tier B: on both ETH and BNB).
- Among eligible candidates: highest annualized cash yield (Tier B: mean of ETH and BNB); tie within 0.5 pp → lower MDD.
- If no candidate is eligible for a tier: that tier is NO-GO and its hold-outs are not run.

## Run checks
6 Tier A configs × BTC + 6 Tier B configs × (ETH, BNB), each at 1× and 1.5× costs = 36 runs; 0 errors; gap ≤ 0.01 USDT; no warm-up bar scored.

## Disclosure
The calibration span was used by earlier studies (see R2). **One smoke run was seen during R7 (2026-12-24): BTCUSDT, step_pct 0.025, K 0.5, calibration span, 1× and 1.5× runs: NO-GO (MDD 34.4%, yield 5.75%, integrity 1.088, 6 cycles, 17 lots held at the end with −2,772 USDT unrealized; stress yield 5.53%).** No other candidate result has been seen. The R8 PLAN must repeat this disclosure.
