# T3 – Two-vault ledger, session and metrics: requirements
Section T3 of [trend-following-v1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
Status: done (2026-12-30). Source: [docs/TREND_FOLLOWING_V1_SPEC.md](../../../../docs/TREND_FOLLOWING_V1_SPEC.md) sections 1, 5, 6.

## Ledger (`ledger.py`)
1. Vaults: `C_op` (starts at `C_0`) and `W_cf` (starts at 0, never decreases). `E_op = C_op + sum(Q_sym * mark_sym)`, `I_op = E_op / C_0`, `E_total = E_op + W_cf`. Accrued Earn interest not yet settled (`pending`) is outside `E_op`.
2. Every bar accrues `C_op * r_earn / 8760` into `pending` (uninvested cash only; open positions earn nothing).
3. At the `23:00 UTC` close of the last day of each UTC month: `E_pre = E_op + pending`. If `E_pre > C_0`: `W_cf += min(0.70 * pending, E_pre - C_0)`, the rest goes to `C_op`. Else all of `pending` goes to `C_op`. `pending` becomes 0.
4. On a closed trade, `net_proceeds` is credited to `C_op` first. If `pi_net >= 3.0 * r_unit` and `E_op > C_0` (after the credit), sweep `min(0.50 * pi_net, E_op - C_0)` from `C_op` to `W_cf` (`C_op >= net_proceeds > 0.5 * pi_net`, so cash covers it). After a sweep `E_op >= C_0`.
5. Book identity (checked every bar, gap `<= 1e-9`): `C_op + W_cf + pending + open cost basis = C_0 + sum(pi_net) + accrued Earn`. Coin identity: `bought - sold - held = 0` per symbol.

## Session (`session.py`)
6. Modes: single (`C_0` 10,000, `w_max` 0.95) and portfolio of 3 or 4 coins from `BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT` (`C_0` 10,000 per coin, `w_max` 0.25, one shared `C_op`). All frames must have the same `Time` index (`align_frames` cuts them to the common bars).
7. Bar `t`, in this order: (1) gap exits on positions held from earlier bars, in config symbol order, credit `C_op` and apply the sweep; (2) queued entries for flat symbols in config symbol order, each sized with `E_op` marked at `Open_t` and the remaining `C_op`; (3) intra-bar stop test on every long position, new ones included, then peak update; (4) Earn accrual; (5) at the close: month-end settlement, then on a complete day's `23:00` bar the stop ratchet on long positions and a queued entry for flat symbols with `entry_signal`, executed at the next `00:00` bar only.
8. Positions are marked at `Open_t` during (1) to (3) and at `Close_t` at the close.
9. A queued entry whose `00:00` bar is missing is dropped. A skipped sizing is counted by reason and logged.
10. Each bar records telemetry: `c_op`, `w_cf`, `pending`, `e_op`, `i_op`, `e_total`, `n_long`, `book_gap`, `coin_gap`, cumulative Earn and bonus sweeps. Any gap above `1e-9`, negative `C_op` or falling `W_cf` adds to `errors`.
11. A run on a truncated frame SHALL equal the prefix of the run on the full frame (no look-ahead).

## Metrics (`metrics.py`)
12. Metrics: `total_net_cagr`, `core_mdd`, `i_op_min`, `i_op_end`, `calmar_ratio`, `profit_factor`, `win_rate`, `avg_win_r`, `avg_loss_r`, `payoff_ratio`, `trade_count`, `time_in_market_pct`, `wallet_end`, `annualized_wallet_yield`, `earn_swept`, `bonus_3r_swept`, `max_book_gap`, `max_coin_gap`, `errors`, `buy_and_hold_cagr`, `buy_and_hold_mdd`.
13. Gates (`gates(base, stress)`, base = `cost_mult 1.0` and `r_earn 0.0` (changed from 0.035 in T4: Binance TH has no Earn), stress = `cost_mult 1.5`): (1) `core_mdd <= 0.20` base and `<= 0.22` stress; (2) base `i_op_min >= 0.85` and `i_op_end >= 1.00`; (3) `total_net_cagr >= 0.15` base and `>= 0.12` stress; (4) base `calmar_ratio >= 1.00` and `profit_factor >= 1.60`, stress `profit_factor >= 1.40`; (5) base and stress `max_book_gap <= 1e-9`, `max_coin_gap <= 1e-9`, `errors == 0`. GO needs all five.
