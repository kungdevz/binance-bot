# R3 – Capital partition, 4-vault ledger, watermark split, Earn: requirements

Section R3 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: not started (spec only). Source: `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`.

1. C_0 = B_safe (0.55 C_0, always in Earn) + C_grid,max (0.45 C_0).
2. Four vaults per hour: C_op, R_op, W_cf, V_alpha; Equity_core = C_op + R_op + W_cf + Q_held × Close; conservation to 1e-9 each bar (test, telemetry `cashflow_gap`).
3. W_cf is one-way (ΔW_cf ≥ 0 every bar; test).
4. Watermark split on each net realized profit and Earn payout: I_op = (C_op + R_op + Q_held × Close) / C_0; I_op ≥ 1.00 → 70 / 15 / 15 (W_cf / R_op / V_alpha); I_op < 1.00 → 40 / 60 / 0.
5. Earn: idle cash accrues B_idle × r_earn / 8760 per hour in every state; paid monthly through the split (rate: D3).
6. BEAR_CASH_OUT deficit is covered from R_op first, then C_op; the next cycle's C_op,cycle follows D1.
6b. (moved from R2) Sinking-fund unlock trigger at a closed bar: D_ATR_1d > 0, 1 ≤ lots held ≤ 3, L_rem > 0, R_op ≥ 1.10 × L_rem (reuse `harvester.sinkfund.l_rem`); execution via `GridCycle.exit_all` at the next open, settlement per D1.
7. Session loop: WAIT ↔ ACTIVE with the R1 controller and the R2 cycle, continuous, no capital resets.
8. Metrics and gates (manual §7): hard gates MDD ≤ 25.0%, integrity ≥ 0.80 every bar and ≥ 1.00 at end, wallet yield ≥ 6.5%/yr (1.0×), ≥ 90% positive months, 1.5× yield ≥ 5.0% and MDD ≤ 25.0%; informational MDD ≤ 20.0%, yield ≥ 8.0%.

Common rules (all sections):
- Backtest only, spot plus an isolated simulated futures pod; no exchange calls from the dev Mac.
- Zero parameter sweeps: every constant is fixed by `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`. A change needs a user decision recorded in the README before code.
- No hold-out CSV is opened before R5: `*_holdout.csv`, `*_pyr_holdout.csv`, `*_harv_xs.csv`, and rows with `Time >= 2025-12-15` in any calibration file. Loaders refuse these names (test).
- Harvester v2.0 / v2.1, Pyramid and Barbell results and config hashes stay unchanged.
- All signals are computed at bar close and executed at the next open (no look-ahead, test).
