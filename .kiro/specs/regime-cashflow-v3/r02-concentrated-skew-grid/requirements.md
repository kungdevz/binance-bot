# R2 – Concentrated 9-rung ladder, ATR profit step, inventory skew: requirements

Section R2 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: not started (spec only). Source: `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`.

1. On START_CYCLE, C_alloc = μ × E_max × C_op,cycle with E_max = 0.45.
2. Initial taker buy x_init = 20% of C_alloc at the 00:00 open × (1 + s), split into 3 static sell lots above P0 (spacing of those lots: D2).
3. The other 80% SHALL be spread over M = 9 geometric rungs, r = 0.82^(1/9), P_m = P0 × r^m, weights w_m with K = 0.5 (manual §3.1).
4. Each buy fill SHALL get a LIFO sell target δ_base = max(0.022, 0.60 × ATR1d / Close) fixed at fill time.
5. Prices and quantities SHALL be rounded to tickSize / stepSize and meet minNotional (reuse `filters.py`, `filters.json`).
6. Inventory skew: q = Cost_held / C_alloc; when q > 0.50, unfilled buys widen by γ_buy = 0.25 × (q − 0.50) × ATR1d / P0 and LIFO sell targets compress to max(0.010, δ_base × (1 − 0.80 × (q − 0.50))), re-quoted at bar close.
7. CANCEL_BUYS removes all armed buys; REARM_BUYS restores the unfilled rungs of the current cycle at their (skewed) prices.
8. No same-bar buy-then-sell round trip. If all lots sell, the cycle ends to WAIT.
9. Sinking-fund unlock (manual §4.1): D_ATR_1d > 0, 1 ≤ lots held ≤ 3, L_rem > 0, R_op ≥ 1.10 × L_rem → close all at next open × (1 − s); the wallet is not touched.
10. LIQUIDATE closes all lots at the 00:00 open × (1 − s) with taker fee.

Common rules (all sections):
- Backtest only, spot plus an isolated simulated futures pod; no exchange calls from the dev Mac.
- Zero parameter sweeps: every constant is fixed by `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`. A change needs a user decision recorded in the README before code.
- No hold-out CSV is opened before R5: `*_holdout.csv`, `*_pyr_holdout.csv`, `*_harv_xs.csv`, and rows with `Time >= 2025-12-15` in any calibration file. Loaders refuse these names (test).
- Harvester v2.0 / v2.1, Pyramid and Barbell results and config hashes stay unchanged.
- All signals are computed at bar close and executed at the next open (no look-ahead, test).
