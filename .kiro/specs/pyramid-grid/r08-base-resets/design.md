# R8 – Base position and resets: design

Section R8 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## S0 base position
- Entry: start of a run (X > 0) or after an upper reset when coin value < X × equity.
- Qualifying bar: D_ATR ≤ 0 and not (ADX ≥ 25 rising and −DI > +DI).
- On each qualifying bar close, post a maker buy for 10% of the target coin value at that close; it fills on the next bar if L ≤ price × (1 − δ).
- When the target is reached, P0 = close, compute the grid (R4), go to S1. X = 0 goes straight to S1 with all cash.

## S4 resets
- Upper (close ≥ T): no forced sell. P_mid ← VWAP(W); recompute T, D, M, N and schedules from the current cash and coin; go to S0 if coin value < X × equity, else S1.
- Lower (close ≤ D): freeze the main grid (no main sells or buys). Start a sub-grid with X = 0, cash = the full wallet balance (moved out of the wallet), its own P0 = close and its own grid from R4. The sub-grid follows R6 and R7, and its profits go back to the wallet.
- Return (close > D of the frozen main grid): sub-grid cash goes back to the wallet; its coin merges into the main inventory at its cost; the main grid recenters as in the upper reset.
- Counters: upper resets, lower resets, hours in the sub-grid.

## Ledger
The identity of R6 covers main grid + sub-grid + wallet together.
