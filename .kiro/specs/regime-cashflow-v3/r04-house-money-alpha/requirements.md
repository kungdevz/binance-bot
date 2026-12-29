# R4 – House-money alpha futures pod: requirements

Section R4 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: not started (spec only). Source: `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`.

1. Funded only by V_alpha; core principal risk 0 (V_alpha can reach 0, never below; no transfer from C_op, R_op or W_cf; test).
2. Entry at the 00:00 open after a 23:00 signal, only if V_alpha ≥ 100 USDT and no open position:
   - long: ER14d > 0.45 and C_d > H20 and C_d > SMA120d;
   - short: ER14d > 0.45 and C_d < L20 and regime = BEAR_CASH_OUT.
3. Size: Q = floor(min(0.08 × V_alpha / (2.0 × ATR4h), 3.0 × V_alpha / P_entry) / stepSize_perp) × stepSize_perp; isolated margin.
4. Initial stop 2.0 × ATR4h; Chandelier trail 3.0 × ATR4h on 4h bars, monotonic.
5. Fills on perp klines (not spot) with funding applied hourly (user rule: hedge valued with futures data).
6. A closed trade with net profit ≥ 3 × 0.08 × V_alpha,entry sweeps 50% of profit to W_cf; the rest stays in V_alpha.
7. Isolated liquidation is modeled; a loss is capped at the position margin.

Common rules (all sections):
- Backtest only, spot plus an isolated simulated futures pod; no exchange calls from the dev Mac.
- Zero parameter sweeps: every constant is fixed by `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`. A change needs a user decision recorded in the README before code.
- No hold-out CSV is opened before R5: `*_holdout.csv`, `*_pyr_holdout.csv`, `*_harv_xs.csv`, and rows with `Time >= 2025-12-15` in any calibration file. Loaders refuse these names (test).
- Harvester v2.0 / v2.1, Pyramid and Barbell results and config hashes stay unchanged.
- All signals are computed at bar close and executed at the next open (no look-ahead, test).
