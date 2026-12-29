# M2 – Session, stops, ledger, metrics: requirements
Section M2 of [trend-v2-dual-momentum](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
Spec: [docs/TREND_V2_DUAL_MOMENTUM_SPEC.md](../../../../docs/TREND_V2_DUAL_MOMENTUM_SPEC.md) sections 4 to 7.
1. `Position` tracks one coin's cycle (ENTER, TOP_UP, TRIM, FULL_EXIT, gap and intra-bar stop) with fill `Open x (1 +/- s)`, fee `f` on every fill, proportional cost basis on TRIM, a stop that never decreases, and a `ClosedCycle` record (`pi_cycle = total proceeds - total cost`).
2. `Ledger` holds `C_op` and `W_cf` (never decreases). After a full close with `pi_cycle > 0` and `E_op > C_0`, `min(0.20 pi_cycle, E_op - C_0)` moves to `W_cf`.
3. `run_session` runs on the sorted union of hourly timestamps. A coin is unlisted before its first bar. A missing bar carries the last Close for marks, skips stop checks and holds that coin's pending order for its next present bar.
4. Bar order: (1) gap stops, (2) queued sells, (3) queued buys (TOP_UP then ENTER), (4) intra-bar stops and peak, (5) Close marks, 23:00 UTC ratchet, Sunday 23:00 evaluation that replaces every pending order. A stop cancels that coin's pending order; the coin stays in USDT until the next Sunday.
5. Conservation per bar: book gap and per-coin quantity gap at most 1e-9.
6. `compute_metrics` and `gates` implement the exact formulas of the M2 brief (span, `E_start`, CAGR, core MDD, `I_op`, Calmar, profit factor, wallet yield, gaps, equal-weight benchmark; gates G1 to G5).
7. Synthetic data only; no `.csv` opened; no import from `archive/` or `trend_v1`.