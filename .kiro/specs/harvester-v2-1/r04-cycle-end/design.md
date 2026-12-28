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

## As built (2026-12-25)
- New `sinkfund.py`: `l_rem(cost, qty, close, taker_fee, s_slip)` and `fires(d_atr, n_lots, loss, r_op)` (D_ATR > 0, 1 ≤ lots ≤ 4, L_rem > 0, R_op ≥ 1.10 × L_rem; NaN D_ATR never fires).
- `engine.py`: `held_lots()` lists every held rung, recycler and base lot (dust is not a lot); `liquidate_all(fill)` sells them as one taker close of kind `unlock` (ref = number of lots), drops their resting sells and books the result through the normal ledger (a loss stays in operating cash, nothing goes to the wallet).
- `session.py`: at each close of an ACTIVE v2.1 cycle that did not sell out, `_sinking_fund_fires` estimates L_rem with the close, taker fee × cost_mult and `taker_slippage` (same 3-term model as the entry, sell side), then sets `pending_unlock`. At the next open `_unlock` sells at Open × (1 − s_slip), then calls the sell-out path (cancel buys, roll reserve, WAIT). It does not count as an organic sell-out. If the sinking fund fires, the recycler is not updated at that close.
- Deficit: the reserve rolls into operating cash after the loss, so C_op,next = cash + reserve = C_op,prev + R_op − L (tested). `deficit_paid` = min(reserve, loss); `unamortized_deficit` = the part above the reserve (gap at the open). The wallet is never touched (tested).
- Metrics: `assess` adds `sinking_unlocks`, `deficit_paid`, `unamortized_deficit`; unlock closes are excluded from the gap-fill counts. v2.0 runs report 0 for the new keys.
- Order of checks at a close: organic sell-out first, then sinking fund, then the recycler.
- Tests: `tests/test_harvester21_r04_cycle_end.py` (19); harvester total 169 pass.

