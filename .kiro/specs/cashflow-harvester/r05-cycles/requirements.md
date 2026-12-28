# R5 – Entry, sell-out and re-anchoring: requirements

Section R5 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. A cycle SHALL start after a 1h close t with −2.2 ≤ D_ATR ≤ 0: the base (X_init) is bought as a taker order at open_{t+1} (taker fee + half spread + 3-term slippage), P0 = that fill price, then the 5 base-lot sells and all N rung buys are placed. Otherwise the coin SHALL stay 100% in USDT.
2. Sell-out: when all base lots and all rung lots are sold (coin below one MIN_NOTIONAL), the engine SHALL cancel the armed rung buys and wait in USDT for the entry zone; then re-anchor at that close.
3. The engine SHALL NEVER re-anchor lower while any lot is held. Below the floor no new buy levels exist; held rungs keep harvesting their own bounces.
4. At a re-anchor the new operating capital SHALL be the operating cash (it includes the 20% reserve); allocations SHALL scale to it with the tier's exact split.
5. The state SHALL be decided at a bar's close and apply from the next bar.
