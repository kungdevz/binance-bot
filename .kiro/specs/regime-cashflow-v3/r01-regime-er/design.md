# R1 – Daily indicators, Kaufman ER and 3-state regime machine: design

Section R1 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: draft, to review before code.

- Proposed location: new package `grid_bot/strategy/regime_v3/` (D8). `regime.py` holds `daily_frame(df_1h) -> DataFrame` (one row per UTC day, values known at the 23:00 close) and `MacroRegimeController.step(row) -> (state, actions)`.
- States: `WAIT`, `SIDEWAYS_HARVEST`, `DEFENSIVE_FREEZE` (both ACTIVE), `BEAR_CASH_OUT` (cash, behaves as WAIT for re-entry). Actions: `START_CYCLE`, `CANCEL_BUYS`, `REARM_BUYS`, `LIQUIDATE`.
- The bear counter increments on each daily close meeting the bear rule and resets otherwise; LIQUIDATE fires at count 2.
- `sellout_while_frozen()` returns the controller to WAIT (called by the session in R2/R3).
- Reuse: VWAP / ATR / D_ATR from Harvester v2.1 indicators (`indicators21.py`) and `cex_grid_math.py`; VWAP formula is D4.
- Gap rule proposal: a day counts only if its 23:00 bar exists; otherwise carry the previous day's state (D-item if the user disagrees).
