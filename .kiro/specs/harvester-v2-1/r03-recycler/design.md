# R3 – Sub-floor elastic recycler: design

Section R3 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## State machine per slot j
IDLE → (qualifying close, anti-stacking passes) → ARMED_BUY at P_target,j (qty = floor(q_rec / P) to step; ≥ 2 × MinNotional) → (fill) → HOLDING_LOT with its sell → (sell fill) → IDLE (re-armed from the next qualifying close; the same-bar rule applies).

## Rules fixed by the PDF
Activation and anchor as above; targets spaced δ_rec (3% A, 4% B) below P_ref: slots reach P_ref × 0.76 (A) / 0.68 (B). Re-quote only on drift ≥ δ_rec; anti-stacking with 0.5 δ_rec; exit sells never cancelled; unfilled buys cancelled when price is back above P_floor.

## Open points (agent defaults; please confirm)
1. **Drift sign.** The PDF writes (P_target − P_armed) / P_armed ≥ δ_rec. Default: use the absolute drift (both a rising and a falling VWAP re-quote).
2. **Leaving the zone.** The PDF requires −2.2 ≤ D_ATR ≤ 0 to be active but does not say what happens to a resting ARMED_BUY when D_ATR falls below −2.2 (panic) or rises above 0. Default: cancel ARMED_BUY to IDLE as soon as the activation condition stops holding (no knife-catching with resting bids), re-arm when it holds again.
3. **Slot count in the sell-out test** (R4): recycler lots count like every other lot.
4. **Capital use.** The 8 slots hold C_rec idle until price is below P_floor (it stays in the 45% / 40% exposure ceiling only once filled).
5. **Fills inside a bar** use the same walker; recycler buys are offered below the main-rung buys (lower prices), so at most one buy and one sell trigger per call as in v2.

## Implementation
New `recycler.py` (`RecyclerSlot`, targets, drift, anti-stacking, pure functions) and engine hooks: the engine's `best_buy` / `best_sell` include armed recycler buys and holding recycler sells with keys ("C", j, since); `engine.update_recycler(t, close, d_atr, vwap)` runs at each close before the next bar; ledger and dust as for rungs.
