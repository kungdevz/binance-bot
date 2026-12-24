# R3 – Ladder math and exchange precision: design

Section R3 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Numbers (user spec, verified)
| | Tier A | Tier B |
|---|---|---|
| Spacing between rungs | 1 − 0.65^(1/15) = 2.83% | 1 − 0.50^(1/12) = 5.61% |
| Rung notional K = 0 | 300.0 USDT each | 250.0 USDT each |
| Rung notional K = 0.5 | 240.0 (rung 1) → 360.0 (rung 15) | 200.0 → 300.0 |
| Base lots | 5 × 300 USDT | 5 × 200 USDT |
| Smallest order vs 2 × MIN_NOTIONAL (10 USDT) | 240 ≥ 10 | 200 ≥ 10 |

## Exchange filters
From the committed snapshot `grid_bot/strategy/harvester/filters.json` (R2); the table below was the pre-fetch estimate.

Drawdown percentages below do not depend on the capital (10,000 USDT scales every order).

## Rounding and dust
- Buy order: qty = floor_to(q_usdt / P_buy, step); coin received = qty × (1 − f_maker) (fee in coin, v1 R5).
- Paired sell qty = floor_to(net coin of the lot, step); the remainder (< 1 step) goes to a per-coin dust pool at the lot's cost share.
- Dust pool: added to the next base-lot or paired sell whose total still floors to whole steps; at a sell-out, dust worth less than MIN_NOTIONAL counts as sold out (its value stays in equity at the close).
- Price filters: buy prices floor to tick, sell prices ceil to tick (never sell below P_buy × (1 + step_pct)).

## Worst-case drawdown, all rungs and base filled, 0.1% buy fee (computed 2026-12-24)
| | at the floor | crash −45% (A) / −65% (B) | MDD reaches 25% at | MDD at −84% (A) / −94% (B), 2018 |
|---|---|---|---|---|
| Tier A, K 0 / 0.5 | 13.2% / 12.6% | 20.4% / 19.9% | about −51% | about 48% |
| Tier B, K 0 / 0.5 | 12.8% / 12.2% | 20.9% / 20.5% | about −72% | about 37% |
The bound holds for falls from the anchor down to about −51% (BTC) and −72% (alts). **The 2018 bear market (BTC −84%, ETH −94% from the top) breaks the 25% gate if the anchor sits near the top**; the temporal hold-out tests exactly this. User decision: no mechanics change; such a coin can be CONDITIONAL GO (R9). With price at zero the loss is the full exposure: 60% (A), 40% (B).
