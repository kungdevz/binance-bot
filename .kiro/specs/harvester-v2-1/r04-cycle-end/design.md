# R4 – Cycle end: sell-out, sinking-fund unlock, compounding: design

Section R4 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## Notes
- The sinking-fund unlock is the only place sells are cancelled; it ends the cycle.
- L_rem uses the signal bar's close and the taker fee and slippage of the entry; the execution price is the next open with the same slippage terms; the realized deficit may differ from the estimate (reported). If the executed deficit exceeds the reserve (gap), the shortfall stays in operating cash (reported as `unamortized_deficit`).
- If L_rem = 0 (remaining lots would sell at a profit) nothing fires; their maker sells stand.
- C_op,next > C_op,prev holds by construction when R_op ≥ 1.10 × L_rem > 0, and when L = 0 whenever R_op > 0.
- Remark: with the R8 end states (13–19 lots held) the ≤ 4 lots condition would not fire; the v2.1 floor depth and recycler change that picture and the study will report how often it fires.

## Decisions (user, 2026-12-25)
1. D_ATR is the ATR_1d version of R1. The trigger is D_ATR > 0 and 1 ≤ |Held_all| ≤ 4 (inclusive), with R_op ≥ 1.10 × L_rem and L_rem > 0.
2. The loss is absorbed only by the operating reserve; the Cash-Flow Wallet stays strictly untouched.
3. Lots counted: each filled rung, base lot and recycler slot is one lot; dust is not. Executed at Open_{t+1} as a taker; the estimate is not re-checked at the open.

## Implementation
`session.py`: sell-out test includes recycler lots; `sinking_fund(t, close, d_atr, ...)` returns a decision at the close; the sale is booked at the next open via `engine.liquidate_all(price_fill)` (taker fee in cash, bulk slippage from the fills module); counters `sinking_unlocks`, `deficit_paid`, `unamortized_deficit` in telemetry.
