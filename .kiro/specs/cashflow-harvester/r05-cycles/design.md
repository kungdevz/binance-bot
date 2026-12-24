# R5 – Entry, sell-out and re-anchoring: design

Section R5 of [cashflow-harvester](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Phases
WAIT (100% USDT, waiting for −2.2 ≤ D_ATR ≤ 0) → ACTIVE (base lots and rungs live) → sell-out → WAIT.
- Start of a run: WAIT until the first bar with all indicators and D_ATR in the zone.
- Base purchase at the cycle start: a maker buy at the entry close valid for the next bar only (v1 S0 rule: fills if low ≤ price × (1 − δ), at price × (1 + S_spread), fee in coin); if it does not fill, the cycle start is retried at the next qualifying close (counted). Rungs are armed only after the base fills.
- Sell-out test at each close: no base lot and no rung lot held (dust ignored as in R3). Armed rung buys are cancelled at that close.
- Re-anchor: C_operating_new = operating cash (initial capital share + all 20% shares − nothing lost); X_init, G, buffer scale with C_operating_new; rung notionals recomputed; the 2 × MIN_NOTIONAL check runs again.
- The wallet is never part of C_operating.

## Counters
cycles started, sell-outs, base-entry retries, hours in WAIT / ACTIVE, hours below the floor, lots held at the end.

## Open point (no answer assumed)
A long fall below the floor leaves the coin in ACTIVE for years (no re-anchor lower by rule). Reported as "hours below the floor".
