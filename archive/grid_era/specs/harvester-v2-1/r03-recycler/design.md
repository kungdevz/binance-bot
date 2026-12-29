# R3 – Sub-floor elastic recycler: design

Section R3 of [harvester-v2-1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

## State machine per slot j
IDLE → (qualifying close, anti-stacking passes) → ARMED_BUY at P_target,j (qty = floor(q_rec / P) to step; ≥ 2 × MinNotional) → (fill) → HOLDING_LOT with its sell → (sell fill) → IDLE (re-armed from the next qualifying close; the same-bar rule applies).

## Rules fixed by the PDF
Activation and anchor as above; targets spaced δ_rec (3% A, 4% B) below P_ref: slots reach P_ref × 0.76 (A) / 0.68 (B). Re-quote only on drift ≥ δ_rec; anti-stacking with 0.5 δ_rec; exit sells never cancelled; unfilled buys cancelled when price is back above P_floor.

## Decisions (user, 2026-12-25)
1. Re-quote on the unsigned drift |P_target,j − P_armed,j| / P_armed,j ≥ δ_rec.
2. Resting ARMED_BUY orders are purged to IDLE when D_ATR leaves [−2.2, 0] or Close ≥ P_floor; slots re-arm when the activation condition holds again.
3. Recycler lots count like every other lot in the sell-out and sinking-fund tests.
4. The 8 slots hold C_rec idle until a qualifying close; filled capital counts toward the 45% / 40% exposure ceiling.
5. Fills use the same walker; recycler buys sit below the main-rung buys (one buy and one sell trigger per call as in v2).

## Implementation
New `recycler.py` (`RecyclerSlot`, targets, drift, anti-stacking, pure functions) and engine hooks: the engine's `best_buy` / `best_sell` include armed recycler buys and holding recycler sells with keys ("C", j, since); `engine.update_recycler(t, close, d_atr, vwap)` runs at each close before the next bar; ledger and dust as for rungs.

## As built (2026-12-25)
- `recycler.py`: `RecSlot`, pure rules `qualifies`, `p_ref`, `target`, `drifted` (unsigned, inclusive), `stacked` (0.5 × δ_rec × P_target). P_ref falls back to P_floor while VWAP_7d is NaN.
- `engine.py`: `rec` slots created at `open_cycle` (v2.1 tiers only); `best_buy` / `best_sell` include armed buys and held sells with keys ("C", j, since); `update_recycler(t, close, d_atr, vwap)` runs at each close of an ACTIVE cycle (not on the sell-out bar) and stamps new orders with since = t, so they fill from t + 1. Closes of recycler lots have `kind="rec"` and use the same 80/20 split. `lots_held`, `coin_held`, `cost_held` include recycler lots, so they block the sell-out and enter the cash-flow gap. `session.step` takes `vwap` (from `vwap_168`); `run` passes it.
- The sell price is set from the actual buy fill price (gap fills included): ceil(P_buy × (1 + step_pct) / tick) × tick.
- Choices the spec left open: (1) a slot whose re-quoted target is blocked by anti-stacking returns to IDLE; (2) slots only quote inside an active cycle, because P_floor is defined from the cycle anchor P0; (3) a slot quote that is not a valid order (< 2 × MinNotional or minQty) raises `LadderError`, never skipped silently; (4) all armed recycler buys are purged at a sell-out with the other buys.
- Tests: `tests/test_harvester21_r03_recycler.py` (16); harvester total 150 pass.

