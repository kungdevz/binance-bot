# R8 – Base position and resets: design

Section R8 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## S0 base position
- Entry: start of a run (X > 0), or after an upper reset when coin value < X × (cash + coin value). The wallet is excluded from the target: it is never reinvested.
- Qualifying bar: D_ATR ≤ 0 and not (ADX ≥ 25 rising and −DI > +DI).
- On each qualifying bar close, post one maker buy tranche of 10% of the target coin value at that close price. It lives for the next bar only: it fills if that bar's low ≤ price × (1 − δ), at price × (1 + S_spread) (manual §7.1, base tranches pay the spread), maker fee taken in coin; otherwise it is cancelled.
- Done when coin value ≥ X × (cash + coin value), or after 14 days (336 bars) in S0, whichever comes first; the timeout starts the grid with whatever coin is held (counted as `s0_timeouts`).
- At completion: P0 = close, P_mid = VWAP(W) at that close, compute the grid (R4), go to S1.
- X = 0: no base position, so no D_ATR gate; go straight to S1 at the first bar with all indicators, P0 = close. The buy side only fills below P0, so no coin is bought at a top.

## S4 resets
- **Upper** (close ≥ T): no forced sell. P_mid ← VWAP(W); recompute T, D, M, N and schedules from the current cash and coin; go to S0 if coin value < X × (cash + coin value), else S1.
- **Lower** (close ≤ D): freeze the main grid (no main buys or sells; locks still tracked).
  - If the wallet holds at least one minimum-notional order, move the whole wallet to a sub-grid: X = 0, its own P0 = close, its own grid from R4 and its own trigger state, governed by the same state machine (R7) as the main grid. Sub-grid realized profits go back to the wallet.
  - If the wallet is too small, nothing trades; the frozen main grid waits.
- **Return** (close ≥ D × (1 + M) of the frozen main grid, one spacing above D to avoid flapping): sub-grid cash goes back to the wallet; its lots merge into main base inventory at their cost; the main grid recenters as in the upper reset.
- Counters: upper resets, lower resets, hours frozen, hours in the sub-grid, returns.

## Ledger
The R6 identity covers main grid + sub-grid + wallet together; a merge moves cost and coin without changing equity.
