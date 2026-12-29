# R3 – Ladder math and exchange precision: requirements

Section R3 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. Rung prices SHALL be P_buy[i] = P0 × floor_frac^(i / N), i = 1..N (Tier A: N 15, floor 0.65; Tier B: N 12, floor 0.50).
2. Rung notionals SHALL be q_usdt[i] = G × w_i / Σw with w_i = 1 + K (i − 1) / (N − 1), where G is the buy-grid allocation; K ∈ {0, 0.5}.
3. Paired sells SHALL be P_sell[i] = P_buy[i] × (1 + step_pct); base-lot sells P0 × (1 + m × step_pct), m = 1..5.
4. Filters SHALL come from the committed snapshot (R2). Quantities SHALL floor to stepSize, buy prices floor and sell prices ceil to tickSize; every rung and base lot SHALL be at least 2 × MIN_NOTIONAL, else the config is invalid (error, not a silent skip).
5. A paired sell SHALL sell the lot's net coin floored to stepSize; the remainder below one step SHALL be tracked as dust and never block a sell-out.
