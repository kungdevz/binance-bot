# R2 – Ladder, partition and drawdown bound: requirements

Section R2 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. Main rung prices SHALL be P_buy,i = P0 × f^(i / N_main), i = 1..N_main; notionals q_i = C_main × w_i / Σw, w_i = 1 + K (i − 1) / (N_main − 1).
2. The base SHALL be split into M equal lots selling at P0 × (1 + m × step_pct), m = 1..M.
3. Every main rung, base lot and recycler slot SHALL be ≥ 2 × MinNotional and ≥ minQty after rounding, else `LadderError`.
4. Invariants for every bar: operating cash ≥ C_buf and coin at cost ≤ (1 − α_buf) × C_op.
5. A helper SHALL compute the analytical worst-case drawdown and the crash level at which it reaches 25%.
