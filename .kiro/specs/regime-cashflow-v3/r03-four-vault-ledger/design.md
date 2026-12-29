# R3 – Capital partition, 4-vault ledger, watermark split, Earn: design

Section R3 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: done (2026-12-28). Code in `grid_bot/strategy/regime_v3/` (D8).

## Files
- `ledger.py`: `Ledger` (vault balances, split, Earn accrual / settlement, D1 exit settlement, reserve roll, alpha hooks, counters). Pure bookkeeping; C_op = `c_free` + the cycle cash passed in by the session.
- `sinkfund.py`: `unlock_fires(d_atr_1d, n_lots, l_rem, r_op)` with max 3 lots and margin 1.10; L_rem from `harvester.sinkfund.l_rem`.
- `session.py`: `hourly_frame(df_1h, daily)` (hourly VWAP7d, visible ATR_1d, hourly D_ATR_1d, ATR_1h) and `RegimeV3Session.run(df_1h, score_from=None) -> DataFrame` telemetry.
- `metrics.py`: `run_metrics(tel, c0)` and `gates(base, stress)`.
- `config.py`: unlock and gate constants; `RegimeV3Config.period` ("current" / "temporal") selects the filter snapshot (D6: BNB tick 0.0001 for 2017–2021).

## Ledger
- Start of a cycle: `c_free −= C_alloc` (the cycle works with it; its unspent cash still counts as C_op and earns when not armed).
- Profitable close record → `realized += π`, split by I_op: shares added to W_cf / R_op / V_alpha. Losing close → `realized += π` only (the proceeds are already in the cycle cash).
- `unamortized_deficit` is telemetry: it grows by the excess loss of an exit and shrinks by the R_op share of later splits (that is how principal is rebuilt); recovery mode itself is decided only by I_op < 1.00.
- Earn: `accrue(idle)` each bar; `settle_earn(i_op)` moves the accrued amount through the split (`earn_settled`).
- Exit: `settle_exit(cycle_cash, loss, kind)`: `c_free += cycle_cash + r_op`, `r_op = 0`, deficit counters. Sell-out: `c_free += cycle_cash`, then `roll_reserve()`.
- Alpha (R4): `alpha_pnl(x)` (V_alpha += x, must stay ≥ 0), `sweep_alpha(amount)` (V_alpha → W_cf).

## Session details
- Hourly D_ATR_1d,t = (Close_t − VWAP7d_t) / ATR_1d, ATR_1d of the latest complete day whose 23:00 close is ≤ t (same visibility as Pyramid `compute_indicators`). Used by the unlock check; the regime uses the daily frame of R1.
- START_CYCLE at Open_t: C_op,start = C_op (all free cash), μ and δ_base,0 from the decision day (daily row), slippage on Q = 0.2 C_alloc / Open with the previous bar's ATR_1h / Close / Volume. Exits use the same previous-bar inputs with Q = lot coin.
- One `GridCycle` object per session (its dust pool carries across cycles; dust is valued and counted).
- Bars before `score_from` are skipped (indicators still use them). Telemetry per bar: time, state, active, frozen, c_op, r_op, w_cf, v_alpha, coin, close, equity_core, i_op, inflow, earn_accrued, book_gap, coin_gap.

## Metrics
- MDD on equity_core over scored bars. Wallet yield = W_cf,end / C_0 × 8760 / scored hours (simple annual rate). Months: UTC calendar months; full if ≥ 672 scored hours; positive if Σ inflow > 0. Active-month share: full months with at least one ACTIVE hour.
