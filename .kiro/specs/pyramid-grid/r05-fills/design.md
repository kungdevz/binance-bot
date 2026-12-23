# R5 – Fills: design

Section R5 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Grid (maker) fills
- Buy fills when L ≤ B × (1 − δ); sell fills when H ≥ S × (1 + δ); δ = 0.03%. Fill price = trigger price.
- Gap: if the bar opens beyond a trigger (open ≤ B for a buy, open ≥ S for a sell), it fills at the open price (taker fee, no extra slippage).
- Fee: maker 0.1%. Buy: coin received = Q × (1 − f); cash paid = Q × price. Sell: cash received = Q × price × (1 − f).

## Path inside a bar
- Default: up bar (C ≥ O, a doji counts as up): O → L → H → C; down bar: O → H → L → C.
- No round trip inside one bar: a lot bought in a bar cannot be sold in the same bar (and a level sold cannot be rebought in the same bar). This removes the optimistic buy-then-sell on the same range.
- Several fills per bar: walk the path; after each fill the engine returns the new triggers, and the walk continues from the fill price.
- Adverse option: the reverse path (up bar O → H → L → C, down bar O → L → H → C) and at most one fill per side per bar. Reported for the winner next to the default (R10 stress).

## Bulk (taker) fills after unlock
- S_total = S_spread + α × (ATR_1m / C) + η × (ATR_1m / C) × √(Q / V_1m)
- S_spread = 0.015% (BTC, ETH), 0.02% (BNB); α = 0.10; η = 0.20; ATR_1m = ATR_1h / √60; V_1m = 1h Volume / 60.
- Buy price = trigger × (1 + S_total), sell price = trigger × (1 − S_total); taker fee 0.1%.
- Cost multiplier (1.0 normal, 1.5 in the stress test) scales fees and slippage.
