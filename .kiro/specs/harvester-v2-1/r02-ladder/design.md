# R2 – Ladder, partition and drawdown bound: design

Section R2 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Numbers (computed 2026-12-24)
- Tier A, K 0.5: Σw = 25 × 1.25 = 31.25, q_1 = 80.00, q_25 = 120.00 USDT (K 0: 100.00). Tier B, K 0.5: Σw = 22 × 1.25 = 27.5, q_1 = 80.00, q_22 = 120.00 (K 0: 100.00). Base lots 200 USDT each. Recycler slots 125 USDT each.
- Smallest order 80 USDT ≥ 2 × 5 for every symbol; the per-symbol check runs against `filters.json`.

## Analytical worst-case drawdown (PDF §8.1), recomputed
Worst case: after entry at P0 price falls to P_crash < P_floor, filling the base, every main rung and all 8 recycler slots at an average 0.85 × P_floor, no bounce. Q_max = C_init / P0 + Σ q_i / P_buy,i + C_rec / (0.85 P_floor) (net of the 0.1% buy fee); MDD = 1 − (C_buf + Q_max × P_crash) / C_op.
| | PDF | Recomputed (K 0.5, fee 0.1%) |
|---|---|---|
| Tier A at −73% (P_crash 0.27 P0) | 21.8% | **22.8%** (K 0: 23.1%) |
| Tier B at −82% (0.18 P0) | 22.7% | **23.3%** (K 0: 23.6%) |
| 25% reached at | not given | **−75.7%** (A), **−83.8%** (B) from P0 |
| price → 0 | not given | 45.0% (A), 40.0% (B): the exposure ceiling |
The PDF's two figures cannot be reproduced under its stated assumptions (they sit about 1 pp below), but both bounds stay ≤ 25%. The bound is conditional: BTC 2018 (−84% from the top) and 2022 (−77%) would exceed 25% if the anchor sat at the top. No change proposed; the temporal hold-out will show it.

## Implementation notes
`ladder.build` is generalized by the tier's N, floor and lot count; `ladder.rec_slots(cfg, c_op)` returns the slot notionals; `ladder.worst_case_drawdown` gains the recycler term (`rec_share`, `rec_price_frac = 0.85`).
