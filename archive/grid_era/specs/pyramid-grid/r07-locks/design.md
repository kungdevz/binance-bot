# R7 – Locks: design

Section R7 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## States
S1 ACTIVE, S2 LOCK_BUY, S3 LOCK_SELL (S0 and S4 in R8). `next_state(prev, ind)` is a pure function evaluated at each 1h close, using the latest closed 4h and 1d values; the result applies from the next bar.

## Conditions
- Rising ADX: ADX_t > ADX_{t−1} on 4h bars.
- Lock-buy condition LB: D_ATR < −2.5, or (ADX ≥ 25 and rising and −DI > +DI).
- Lock-sell condition LS: D_ATR > +2.5, or (ADX ≥ 25 and rising and +DI > −DI).
- Unlock condition U: |D_ATR| ≤ 2.5 and ATR_4h ≤ 1.15 × ATR_4h_mean50 and (ADX < 22 or ADX_t < ADX_{t−1} < ADX_{t−2}).

## Transitions (checked in this order)
1. From S1: LB → S2; else LS → S3; else stay.
2. From S2: LS → S3 (direct switch, see below); else U → S1; else stay.
3. From S3: LB → S2 (direct switch); else U → S1; else stay.
- LB and LS cannot both hold from the ADX part (DI direction); if the shock part of one and the ADX part of the other hold together, the shock part wins (price shock is the faster signal).
- Between ADX 22 and 25 with no U, the state does not change (hysteresis).

## Skipped queues
- In S2 the buy side is virtual: when the bar's path crosses B, append (level price, Q_buy at that layer) to `skipped_buy`, then move B and p exactly as a real buy would (B ← B × (1 − M), p −= 1). S, cash and coin do not change. A real sell fill in S2 follows §4 normally and moves B up to S_filled × (1 − M); queued entries stay.
- S3 mirrors this for sells with `skipped_sell`.
- The queue holds at most the remaining layers of that side.

## Bulk execution after unlock
- At the next real trigger of that side after the state returns to S1 (or after a direct switch frees that side), execute queued quantity + the current layer as one bulk taker order at the trigger price with the R5 slippage, capped by cash or coin. The queue then clears.
- The fill price is the current trigger, which lies at or beyond the deepest queued level: the lock deliberately buys lower (S2) or sells higher (S3) than the crossed levels; the slippage term charges for the size.
- Bulk buys create one lot per queued level (for R6 lot accounting), each with its share of the cost.
- A direct switch S2 → S3 frees the buy side (its queue waits for the next real buy trigger) and locks the sell side.

## Counters
Lock activations per side, hours in each state, bulk orders, bulk slippage cost, re-locks within 24 h of an unlock (flapping check).
