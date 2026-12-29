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

## As built (2026-12-25)
- `ladder.build` already used the tier's N, floor and lot count, so the 25 / 22 rungs and 5 / 4 lots needed no change. New: `Ladder.rec_usdt`; `buffer_usdt` now subtracts the recycler budget (5,500 A / 6,000 B; v2.0 unchanged because `rec` is 0). `build` also checks that one recycler slot (125 USDT at the anchor) is a valid order.
- `rec_slots(cfg, c_op)` returns the 8 slot notionals ([] in v2.0). `check_rec_slot(cfg, price, c_op, flt)` raises `LadderError` for a slot quoted at `price`; the slot price is dynamic, so the engine (R3) calls it per quote.
- `worst_case_drawdown` adds the recycler term (below the floor all slots filled at `rec_price_frac` = 0.85 × P_floor); `crash_for_drawdown` passes it through. Results: Tier A 22.8% at −73% and 25% at −75.7%; Tier B 23.3% at −82% and 25% at −83.8%; price → 0 gives 45.0% / 40.0%.
- Test: `tests/test_harvester21_r02_ladder.py` (14). The per-bar invariant is checked on the end state of a random-walk run (cash ≥ C_buf, cost held ≤ (1 − α_buf) × C_op, cash-flow gap 0); the engine has no recycler yet, so the recycler budget is not exercised until R3.

