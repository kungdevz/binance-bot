# R2 – Concentrated 9-rung ladder, ATR profit step, inventory skew: requirements

Section R2 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: done (2026-12-28). Source: `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md` §3; decision D2 of the [README](../README.md) applies.

1. On START_CYCLE, C_alloc = μ_d × 0.45 × C_op,start (μ_d = Mayer multiplier of the decision day).
2. (D2) Initial taker buy x_init = 0.20 × C_alloc at P_entry,0 = Open_{t+1} × (1 + s), funded from C_op. The coin received (net of the taker fee in coin) SHALL be split into 3 equal-quantity static `LIMIT_SELL` lots floored to stepSize, at ⌈P_entry,0 × (1 + δ_base,0)^k / tickSize⌉ × tickSize, k ∈ {1, 2, 3}, δ_base,0 locked at entry. The sub-step remainder goes to a dust pool (coin conserved to 1e-9). Upside lots are never re-bought in the cycle.
3. The other 0.80 × C_alloc SHALL be spread over M = 9 geometric rungs, r = 0.82^(1/9), P^raw_m = P_0 × r^m with P_0 = P_entry,0, weights w_m = (1 + K (m − 1)/(M − 1)) / Σ, K = 0.5, u_m = w_m × 0.80 × C_alloc. Buy prices floor to tickSize and SHALL be strictly decreasing; Q_m = ⌊u_m / P_m / stepSize⌋ × stepSize; every order SHALL meet minQty and minNotional, else the ladder is invalid (error, never a silent skip).
4. Each downside buy fill SHALL get a LIFO sell target with δ_base = max(0.022, 0.60 × ATR_1d / Close) taken from the last closed bar before the fill (no look-ahead), fixed for that lot. Baseline target ⌈P_fill × (1 + δ_lot) / tick⌉ × tick.
5. Inventory ratio at each bar close: q_t = Cost_held / C_alloc, Cost_held = cost of every held coin (3 upside lots, held downside lots and dust), clamped to [0, 1].
6. q_t ≤ 0.50: unskewed buy prices and baseline sell targets apply. q_t > 0.50 (re-quoted at the close, effective from the next bar):
   - unfilled downside buys: P_m,skewed = ⌊P_m × (1 − 0.25 × max(0, q_t − 0.50) × ATR_1d,t / P_0) / tick⌋ × tick, strictly decreasing, Q re-sized from u_m, minNotional checked;
   - held downside lots: δ_eff = max(0.010, δ_lot × (1 − 0.80 × max(0, q_t − 0.50))), P_sell = ⌈P_fill × (1 + δ_eff) / tick⌉ × tick;
   - the 3 upside lots keep their static targets (D2 exemption).
   Skew is recomputed from the unskewed values at every close (not cumulative).
7. CANCEL_BUYS (DEFENSIVE_FREEZE) SHALL remove every armed buy and keep every resting sell; a downside lot that sells while frozen does not re-arm its buy. REARM_BUYS SHALL restore every unfilled downside rung of the cycle at its current (skewed) price; re-armed orders fill from the next bar.
8. Orders created in bar t (a paired sell after a buy fill, a re-armed buy after a sell, a rearm) fill from bar t + 1: no same-bar buy-then-sell round trip. Maker fills use the Pyramid fill model (`pyramid.fills.walk_bar`, penetration 0.03%, gap at open as taker, fee × cost_mult).
9. When every lot has sold (dust is not a lot) the cycle reports sold-out; the session (R3) then calls `MacroRegimeController.cycle_closed()` (also while frozen).
10. LIQUIDATE / unlock execution: one taker sell of all held lot coin plus whole-step dust at Open × (1 − s), taker fee; armed buys cancel; the cycle returns S_exit, Cost_held and L_actual = Cost_held − S_exit. The vault settlement (D1) and the unlock trigger are R3.
11. Every close is reported with its proceeds, cost and realized result for the R3 watermark split; the cycle holds no vault logic.

Common rules (all sections):
- Backtest only, spot plus an isolated simulated futures pod; no exchange calls from the dev Mac.
- Zero parameter sweeps: every constant is fixed by `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`. A change needs a user decision recorded in the README before code.
- No hold-out CSV is opened before R5: `*_holdout.csv`, `*_pyr_holdout.csv`, `*_harv_xs.csv`, and rows with `Time >= 2025-12-15` in any calibration file. Loaders refuse these names (test).
- Harvester v2.0 / v2.1, Pyramid and Barbell results and config hashes stay unchanged.
- All signals are computed at bar close and executed at the next open (no look-ahead, test).
