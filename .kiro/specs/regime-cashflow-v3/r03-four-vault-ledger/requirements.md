# R3 – Capital partition, 4-vault ledger, watermark split, Earn: requirements

Section R3 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: done (2026-12-28). Source: `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md` §1, §4, §6.2, §7; decisions D1, D3, D6, D7 of the [README](../README.md) apply.

1. C_0 = B_safe (0.55 C_0) + C_grid,max (0.45 C_0). B_safe is never deployed: a cycle only receives C_alloc = μ × 0.45 × C_op,start.
2. Four vaults: C_op (free operating cash + the active cycle's cash), R_op, W_cf, V_alpha (V_alpha,0 = 0). At every hourly bar: book identity C_0 + Σ realized + Σ Earn settled + Σ alpha PnL = C_op + R_op + W_cf + V_alpha + Cost_held (lots and dust) and coin identity Σ coin bought (net of fee) − Σ coin sold = Q_held + Q_dust, both within 1e-9 (telemetry gaps, test). Equity_core = C_op + R_op + W_cf + (Q_held + Q_dust) × Close (V_alpha excluded).
3. W_cf is one-way: ΔW_cf ≥ 0 every bar; nothing debits W_cf or V_alpha except the R4 pod's own PnL on V_alpha (test).
4. Watermark split of each positive net profit π_net > 0 (a profitable lot close or a monthly Earn settlement). I_op = (C_op + R_op + (Q_held + Q_dust) × mark) / C_0, evaluated immediately before the split (mark = fill price of the close, or Close of the settlement bar): I_op ≥ 1.00 → 70 / 15 / 15 (W_cf / R_op / V_alpha) with alpha on, 70 / 30 / 0 with alpha off (D6); I_op < 1.00 → 40 / 60 / 0. A losing lot close stays in C_op (cycle cash); it never debits W_cf or V_alpha.
5. Earn (D3): each hour I_t = B_idle × r_earn / 8760 accrues on B_idle = C_op − notional of armed buys (all of C_op in WAIT, BEAR_CASH_OUT and DEFENSIVE_FREEZE after the cancel); r_earn ∈ {0.035, 0.00}. Accrued interest settles through the split at the 23:00 UTC bar of the last day of each UTC month (fallback: the first later bar if that bar is missing, and the last bar of the run).
6. Taker exits (D1): LIQUIDATE (BEAR_CASH_OUT) and the sinking-fund unlock execute at Open_{t+1} × (1 − s) with the taker fee: unfilled buys cancel, S_exit credits C_op, R_op merges into C_op (R_op,next = 0), so C_op,next = C_op,t + S_exit + R_op,t. deficit_paid += min(L_actual, R_op,t) and unamortized_deficit += max(0, L_actual − R_op,t) when L_actual > 0; counters `sinking_unlocks`, `bear_cashouts`. W_cf and V_alpha are untouched. An unlock returns the controller to WAIT; a bear exit leaves it in BEAR_CASH_OUT.
6b. (moved from R2) Sinking-fund unlock at each hourly close of an ACTIVE cycle: D_ATR_1d,t > 0 (never on NaN), 1 ≤ N_held ≤ 3 (upside and downside lots, dust excluded), L_rem = Cost_lots − Q_lots × Close × (1 − f_taker − s) > 0, R_op ≥ 1.10 × L_rem. Not checked when a LIQUIDATE is already queued.
6c. Organic sell-out (no lot held): remaining buys cancel, cycle cash returns to C_op, R_op rolls into C_op (next C_op,start), controller → WAIT.
7. Session loop per hourly bar (manual §6.2): Open_t queued taker actions (exit, then cancel / re-arm, then START_CYCLE) → R4 open hook → intra-bar fills, splits, Earn accrual → Close_t organic sell-out → month-end Earn settlement → 23:00 UTC regime evaluation → sinking-fund check → skew re-quote → R4 close hook. Continuous, no capital resets. Taker slippage s from the Harvester 3-term model (`harvester.session.taker_slippage`) on the queuing bar's ATR_1h, Close and Volume.
8. Metrics and gates (manual §7, D7): core MDD ≤ 25.0%; I_op ≥ 0.80 at every scored bar and ≥ 1.00 at the end; wallet yield ≥ 6.5%/yr (1.0×); ≥ 90% positive months over all full scored UTC months (≥ 672 scored hours, WAIT and BEAR months included); 1.5× wallet yield ≥ 5.0%/yr and MDD ≤ 25.0%. Informational: MDD ≤ 20.0%, yield ≥ 8.0%, active-month positive share. Boundaries inclusive.
9. R4 hooks: objects with optional `on_open(session, i, bar)` / `on_close(session, i, bar)`; ledger methods for alpha PnL on V_alpha (V_alpha never < 0) and sweeps V_alpha → W_cf.

Common rules (all sections):
- Backtest only, spot plus an isolated simulated futures pod; no exchange calls from the dev Mac.
- Zero parameter sweeps: every constant is fixed by `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`. A change needs a user decision recorded in the README before code.
- No hold-out CSV is opened before R5: `*_holdout.csv`, `*_pyr_holdout.csv`, `*_harv_xs.csv`, and rows with `Time >= 2025-12-15` in any calibration file. Loaders refuse these names (test).
- Harvester v2.0 / v2.1, Pyramid and Barbell results and config hashes stay unchanged.
- All signals are computed at bar close and executed at the next open (no look-ahead, test).
