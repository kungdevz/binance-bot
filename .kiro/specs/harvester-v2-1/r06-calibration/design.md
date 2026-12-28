# R6 – Calibration study: design

Section R6 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Disclosure the PLAN must carry
- v2.1 was designed after the v2.0 R8 result was seen on the same calibration data (all 18 runs NO-GO; best yields BTC 5.89%, ETH 4.69%, BNB 5.13%; 42–45% (BTC, ETH) and 27–28% (BNB) of the bars below the floor). The gate thresholds were lowered from 8% / 6% to 5% / 4% afterwards; at 5% several seen v2.0 runs would have passed gate 2 (BTC step ≥ 0.025, BNB). Calibration results of v2.1 are therefore biased toward passing; **only the R9 hold-outs are clean**.
- The v2.0 hold-outs (2017–2021 BTC, ETH, BNB; SOL, XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI 2021–2026) were never loaded by any study; they can serve v2.1 once.
- The user decided (2026-12-25) that the R9 hold-out sets stay completely untouched until a tier is frozen.
- Earlier v1 studies used the BTC, ETH, BNB calibration span.

## Run checks
Runs = (6 × BTC + 6 × (ETH, BNB)) × 2 cost levels = 36; errors 0; gap ≤ 0.01 USDT; no entry before scoring; the sweep guard needs a tracked, clean PLAN.md listing every hash.
