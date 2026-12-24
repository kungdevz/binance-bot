# R5 – Entry, sell-out and re-anchoring: design

Section R5 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Phases
WAIT (100% USDT, waiting for −2.2 ≤ D_ATR ≤ 0) → ACTIVE (base lots and rungs live) → sell-out → WAIT.
- Start of a run: WAIT until the first bar with all indicators and D_ATR in the zone.
- Base purchase at the cycle start (user decision 4): taker order at open_{t+1}; fill price = open × (1 + S_spread + slippage terms of R5 v1 fills), fee in coin; P0 = fill price; base-lot sells and rung buys use P0 and rest from bar t+1 (they may fill later in that bar, after the open).
- Sell-out test at each close: no base lot and no rung lot held (dust ignored as in R3). Armed rung buys are cancelled at that close.
- Re-anchor: C_operating_new = operating cash (initial capital share + all 20% shares − nothing lost); X_init, G, buffer scale with C_operating_new; rung notionals recomputed; the 2 × MIN_NOTIONAL check runs again.
- The wallet is never part of C_operating.

## Counters
cycles started, sell-outs, base-entry cost (fee + slippage), hours in WAIT / ACTIVE, hours below the floor, lots held at the end.

## Open point (no answer assumed)
A long fall below the floor leaves the coin in ACTIVE for years (no re-anchor lower by rule). Reported as "hours below the floor".
