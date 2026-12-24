# R4 – Lot engine, fills and wallet: design

Section R4 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## State per coin
operating cash, wallet, reserve (sum of the 20% shares this cycle), anchor P0, rungs[1..N] (state ARMED or HOLDING, lot coin, lot cost), base lots[1..5] (HOLDING or SOLD), dust pool, cycle counter.

## Orders seen by the fill walker
`fills.walk_bar` takes one buy and one sell trigger at a time and asks again after each fill, so the engine returns: the **highest** armed rung buy (price falls through rungs top-down) and the **lowest** resting sell (paired sells and base lots, bottom-up). Each order has a key; a paired sell's origin is its rung's buy key (no same-bar round trip). A rung re-armed in a bar cannot buy again in that bar.

## Accounting
- Buy rung i: cash −= qty × price; lot coin = qty × (1 − f_maker); lot cost = qty × price.
- Paired sell: proceeds = qty × price × (1 − f); realized = proceeds − lot cost. If realized > 0: wallet += 0.8 × realized, reserve += 0.2 × realized, cash += proceeds − 0.8 × realized. If realized ≤ 0 (only possible with gaps or dust): cash += proceeds, nothing to the wallet.
- Base lot m: same, with cost = its share of the base purchase.
- By construction every maker paired sell is profitable (step_pct ≥ 1.5% > round trip 0.2%); losses can only come from taker gap fills, which are counted and reported.

## Exposure ceiling
Coin at cost ≤ (X_init + G) of the cycle's operating capital holds by construction (each rung has one lot at most; base lots are never re-bought). A test checks it every bar.

## Cash
Rung notionals and base lots add up to 60% (A) / 40% (B) of the cycle's operating capital, so the 40% / 60% buffer is cash that no order can spend. Operating cash never goes below the buffer: a test checks cash ≥ buffer − 0.01 USDT at every bar while any rung is armed.
