# R5 – Entry, sell-out and re-anchoring: design

Section R5 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Phases
WAIT (100% USDT, waiting for −2.2 ≤ D_ATR ≤ 0) → ACTIVE (base lots and rungs live) → sell-out → WAIT.
- Start of a run: WAIT until the first bar with all indicators and D_ATR in the zone.
- Base purchase at the cycle start (user decision 4): taker order at open_{t+1}; fill price = open × (1 + S_spread + slippage terms of R5 v1 fills), fee in coin; P0 = fill price; base-lot sells and rung buys use P0 and are created in bar t+1, so (R4 rule) they fill from bar t+2. Slippage uses the signal bar t (ATR_1h, base-coin volume, close): no look-ahead. Half spread: BTC, ETH 0.015%, BNB 0.02% (manual 7.2), all other coins 0.03% (manual mid-cap lower bound; agent choice).
- Sell-out test at each close: no base lot and no rung lot held (dust ignored as in R3). Armed rung buys are cancelled at that close.
- Re-anchor: C_operating_new = operating cash (initial capital share + all 20% shares − nothing lost); X_init, G, buffer scale with C_operating_new; rung notionals recomputed; the 2 × MIN_NOTIONAL check runs again.
- The wallet is never part of C_operating.

## Implementation (R5, 2026-12-24)
`session.py`: `run(df, cfg, start_time, flt, ind)` returns the session, engine and `Telemetry` per 1h bar (phase, operating equity = cash + reserve + coin × close, wallet, combined equity, wallet inflow of the bar, coin, P0). The reserve rolls into operating cash at each sell-out; the next cycle's operating capital is cash + reserve; dust stays in the engine's pool across cycles (coin in − coin out = coin held is tested).

## Counters
cycles started, sell-outs, base-entry cost (fee + slippage), hours in WAIT / ACTIVE, hours below the floor, lots held at the end.

## Open point (no answer assumed)
A long fall below the floor leaves the coin in ACTIVE for years (no re-anchor lower by rule). Reported as "hours below the floor".
