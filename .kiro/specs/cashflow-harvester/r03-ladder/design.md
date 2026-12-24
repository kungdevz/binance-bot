# R3 – Ladder math and exchange precision: design

Section R3 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Numbers (user spec, verified)
| | Tier A | Tier B |
|---|---|---|
| Spacing between rungs | 1 − 0.65^(1/15) = 2.83% | 1 − 0.50^(1/12) = 5.61% |
| Rung notional K = 0 | 30.0 USDT each | 25.0 USDT each |
| Rung notional K = 0.5 | 24.0 (rung 1) → 36.0 (rung 15) | 20.0 → 30.0 |
| Base lots | 5 × 30 USDT | 5 × 20 USDT |
| Smallest order vs 2 × MIN_NOTIONAL (10 USDT) | 24.0 ≥ 10 | 20.0 ≥ 10 |

## Exchange filters
From the committed snapshot `grid_bot/strategy/harvester/filters.json` (R2); the table below was the pre-fetch estimate.

## Exchange filters (pre-fetch estimate)
| Symbol | stepSize | tickSize | MIN_NOTIONAL |
|---|---|---|---|
| BTCUSDT | 0.00001 | 0.01 | 5 |
| ETHUSDT | 0.0001 | 0.01 | 5 |
| BNBUSDT | 0.001 | 0.0001 | 5 |
| SOLUSDT | 0.001 | 0.01 | 5 |
| XRPUSDT | 0.1 | 0.0001 | 5 |
| DOGEUSDT | 1 | 0.00001 | 5 |
| ADAUSDT | 0.1 | 0.0001 | 5 |
BTC/ETH/BNB from Pyramid R4. SOL/XRP/DOGE/ADA values are today's Binance spot filters as I know them; **to verify** against the public `exchangeInfo` (data-api.binance.vision) in R2 before any run. Historical filter changes are not reproduced (as in v1).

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
