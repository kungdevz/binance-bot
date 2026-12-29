# R4 – House-money alpha futures pod: requirements

Section R4 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: done (2026-12-28). Source: `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md` §5; decision D6 of the [README](../README.md) applies.

1. Isolation: funded only by V_alpha (alpha_enabled = True). Fees, slippage, funding and losses move V_alpha only, floored at 0.0 (isolated margin); C_op, R_op and W_cf are never debited (test). A loss beyond V_alpha is absorbed by the isolation and reported (`alpha_absorbed`).
2. Signals at the 23:00 UTC close of day d (spot daily frame of R1; regime after that close's evaluation), queued for the next bar's open (00:00 UTC):
   - LONG: ER14d > 0.45 and Close_d > H20_{d−1} and Close_d > SMA120d;
   - SHORT: ER14d > 0.45 and Close_d < L20_{d−1} and regime = BEAR_CASH_OUT.
   Entry only with no open position and V_alpha ≥ 100 USDT (checked at the signal and at the open). A queued entry whose perp bar is missing is dropped.
3. Sizing: R_unit = 0.08 × V_alpha,entry; Q_raw = R_unit / (2.0 × ATR_4h); Q_max_lev = 3.0 × V_alpha,entry / (P_entry × (1 + 3.0 × f_perp)); Q = ⌊min / stepSize⌋ × stepSize; skip below minQty or minNotional. Isolated margin M = Q × P_entry / 3, so M + entry fee ≤ V_alpha,entry. ATR_4h: Wilder 14 on completed 4h perp bars (00:00–03:00 … 20:00–23:00 UTC), value of the decision close.
4. Stops: initial P_entry ∓ 2.0 × ATR_4h,entry, active from the entry bar. At each completed 4h bar close the Chandelier ratchets monotonically: long max(stop, peak since entry − 3.0 × ATR_4h,t), short min(stop, trough since entry + 3.0 × ATR_4h,t); effective from the next bar.
5. Hourly checks on perp klines: at the open, funding first (positions held through a funding timestamp; rate > 0: longs pay), then a gap through the liquidation price (margin lost) or the stop (fill Open × (1 ∓ s)); intra-bar the nearer of stop and liquidation price triggers (stop fill P_stop × (1 ∓ s)). Funding default 0.0 when no series is given. Taker fee f_perp = 0.0005 × cost_mult (Pyramid hedge value); s = Harvester 3-term taker slippage on the previous perp bar; maintenance margin 0.004.
6. Π_trade = gross PnL − entry fee − exit fee + net funding received. If Π_trade ≥ 3.0 × R_unit, 50% of Π_trade moves from V_alpha to W_cf at once (ledger `sweep_alpha`); otherwise nothing is swept.
7. Session: the pod is wired when alpha_enabled = True and then needs perp klines and perp filters (error otherwise; D6 and the user rule that futures are valued on futures data); alpha_enabled = False runs without a pod (V_alpha stays 0).
8. Metrics: Core MDD on Equity_core = C_op + R_op + W_cf + coin × Close (swept cash included, V_alpha excluded). Also reported: combined equity (core + V_alpha + unrealized pod PnL) and its MDD, alpha_trades, alpha_win_rate, alpha_net_pnl, alpha_swept_to_wallet, v_alpha_end.

Common rules (all sections):
- Backtest only, spot plus an isolated simulated futures pod; no exchange calls from the dev Mac.
- Zero parameter sweeps: every constant is fixed by `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md`. A change needs a user decision recorded in the README before code.
- No hold-out CSV is opened before R5: `*_holdout.csv`, `*_pyr_holdout.csv`, `*_harv_xs.csv`, and rows with `Time >= 2025-12-15` in any calibration file. Loaders refuse these names (test).
- Harvester v2.0 / v2.1, Pyramid and Barbell results and config hashes stay unchanged.
- All signals are computed at bar close and executed at the next open (no look-ahead, test).
