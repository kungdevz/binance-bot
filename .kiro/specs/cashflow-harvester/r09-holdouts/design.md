# R9 – Hold-outs: design

Section R9 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Outcome rule (agent proposal: please confirm)
- A tier is a **paper-trading candidate** only if its config passes all 5 gates on every hold-out coin of that tier (Tier A: BTC 2017–2021; Tier B: ETH and BNB 2017–2021 and SOL, XRP, DOGE, ADA). Otherwise NO-GO; results are documented either way.
- Known risk (R3): from an anchor near the 2017–2018 top, BTC −84% and ETH −94% exceed the structural 25% bound.

## Guard
`grid_bot/tools/pyramid_guard.py` is reused unchanged (tracked, clean PLAN.md with `Config hash:` lines, `.holdout_ran` marker). One PLAN per hold-out set lists both tier hashes.
