# M1 – Momentum allocator: requirements
Section M1 of [trend-v2-dual-momentum](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
Spec: [docs/TREND_V2_DUAL_MOMENTUM_SPEC.md](../../../../docs/TREND_V2_DUAL_MOMENTUM_SPEC.md) sections 1 to 3.
1. `TrendV2Config` holds ordered symbols (subset of the 11), period, `cost_mult` in {1.0, 1.5}; `f_taker = 0.001 x cost_mult`, `slippage = 0.0002 x cost_mult`, `r_earn = 0.0`; deterministic SHA-256 over config and locked constants; invalid input raises.
2. Spot filters for all 11 symbols come from `grid_bot/core/filters`.
3. Any `.csv` path is refused unless a tracked, clean `reports/trend-v2-study/PLAN.md` is passed.
4. `daily_momentum_table` returns causal daily values (spec section 2); incomplete UTC days are bridged; `warm_ready` as defined.
5. `compute_rebalance_targets` applies the absolute gate, top-2 ranking with symbol-order tie-break, vol-targeted weights capped at 0.48, the 0.10 band and the actions ENTER / HOLD / TOP_UP / TRIM / FULL_EXIT with `stepSize` / `minQty` / `minNotional` checks.
6. Active code imports nothing from `archive/` or `trend_v1`; synthetic data only.