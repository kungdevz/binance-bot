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


## Amendment 2026-12-24: manual alignment (user decision)
- S0 qualifying bar: −2.2 ≤ D_ATR ≤ 0 (advantageous entry zone, manual §2.4, math spec Category 1.3) and no strong bear trend at the calibrated θ_lock; below −2.2 no tranche is posted.
- STATE 4 below D, mode `below_d = "hedge"` (user): no sub-grid; the main grid freezes as before and a perpetual short of 50% of the coin held opens at the next bar's perp open (market: taker 0.05% + half spread), isolated 2× leverage, size capped by the futures wallet × leverage. Funding every 8 h (short receives a positive rate). Isolated liquidation when the loss at the bar's perp high leaves less than 0.4% maintenance margin: the position margin is lost. Open only while close ≤ D and −DI_4h > +DI_4h. Close (user rule, "until a new base forms"): (i) new base: close ≤ D × (1 − M) and trend exhaustion (ATR_4h ≤ 1.15 × SMA50, ADX < θ_unlock or falling 2 bars) → close the short and reset the grid at the new VWAP when −2.2 ≤ D_ATR ≤ 0, else stay flat until D_ATR enters [−2.2, 0]; (ii) reclaim stop: close ≥ D × (1 + M) → close the short and resume the grid. Orders execute at the next perp open.
- Capital: 15% of C_total moves to the futures wallet at start (margin reserve); X and the grid use the other 85%. The Cash-Flow Wallet is never used for margin. Hedge PnL, funding and fees stay in the futures wallet; each closed hedge (PnL + funding − fees) counts as a trade in profit factor, weekly net cash flow and balance drawdown.
- Ledger: equity = spot cash + wallet + coin × close + futures wallet + unrealized short PnL; `cashflow_gap` adds the futures identity wallet = reserve + realized + funding − fees.
- Default `below_d = "subgrid"` keeps the earlier behavior for older studies.
