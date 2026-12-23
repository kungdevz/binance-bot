# R7 – Locks: design

Section R7 of [pyramid-grid](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## States
S1 ACTIVE, S2 LOCK_BUY, S3 LOCK_SELL (S0 and S4 in R8). `next_state(prev, ind)` is a pure function evaluated at each 1h close, using the latest closed 4h values.

## Lock rules
- Rising ADX: ADX_t > ADX_{t−1} (4h bars).
- To S2: D_ATR < −2.5, or (ADX ≥ 25 and rising and −DI > +DI).
- To S3: D_ATR > +2.5, or (ADX ≥ 25 and rising and +DI > −DI).
- The shock rule does not wait for ADX.
- Unlock to S1: ATR_4h ≤ 1.15 × ATR_4h_mean50 and (ADX < 22 or ADX_t < ADX_{t−1} < ADX_{t−2}).
- Between 22 and 25 with no unlock condition the state does not change (hysteresis).

## Skipped queues
- In S2 the buy trigger keeps trailing down virtually: every virtual crossing appends (price, Q) to `skipped_buy` and moves B; S and the ledger do not change. S3 mirrors this for sells.
- The queue holds at most the remaining layers of that side.
- After unlock, at the next real trigger of that side, the queued quantity plus the current layer is executed as one bulk taker order (R5 slippage), capped by cash or coin. The queue then clears.

## Counters
Lock activations, hours in each state, bulk orders and their slippage cost.
