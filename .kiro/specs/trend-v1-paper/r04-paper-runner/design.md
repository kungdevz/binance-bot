# R4 – Paper engine and CLI (`init`, `step`, `status`), docs: design
Section R4 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

File `grid_bot/tools/trend_v1_paper.py` (engine, runner, CLI). Reuses `trend_v1` code unchanged: `daily_table`, `align_frames`, `size_entry`, `Position` (gap test, intra-bar test, peak, ratchet), `Ledger` (C_op, W_cf, +3R sweep, Earn, book gap).

## Profiles
`PROFILES = {"r10": ("trend_v1_r10", 0.01, None), "r20": ("trend_v1_r20", 0.02, 0.35)}` → `TrendV1Config(mode="portfolio", symbols=PORTFOLIO_SYMBOLS, risk_per_trade=..., w_max_override=...)`. `r10` has the studied 4-coin hash; its `w_max` is the portfolio 0.25.

## Engine (`PaperEngine`)
- `PaperPosition(Position)`: `fill` keeps `gross_qty`, `fee_coin = gross × 0.001`, `net_qty`, sets `qty = net_qty` (marked coin), `total_entry_cost = gross × P_entry` (USDT paid). `_close` sells `sellable_qty(net + dust, step)`, `net_proceeds = sold × P_exit × (1 − 0.001)`, `pi_net = net_proceeds − total_entry_cost`, `dust = net + dust − sold`. The stop logic is the base class code.
- State JSON: ledger attributes, each position's attributes (time as ISO), dust, `position_id`, queue `{symbol: [exec_day_iso, atr]}`, coin counters `bought`, `fee_coin`, `sold`.
- `process(t, bars, daily)` runs the phases of `TrendV1Session.run` for one hour and writes through the store; the caller holds the transaction. Phase 2 entries use `cfg.w_max`, `cfg.risk_per_trade`, `cfg.f_taker`, `cfg.slippage` and the stored live filters. The `+3R` sweep uses the other positions valued at `Open_t`, as the session does.
- `E_op = C_op + Σ net_qty × Close` (dust is not marked: it has no cost basis and is below one lot step). `I_op = E_op / C_0`, `E_total = E_op + W_cf`.

## Runner
- `cmd_init(store, client, profiles, capital, warmup_days, now_ms=None)`: `now_ms` from `/api/v1/time`; warm-up start = UTC midnight of today minus `warmup_days` days; klines stored; each symbol must have `>= warmup_days` complete days (`daily_table`), else refuse. `last_ts_utc` = last hour that all symbols have.
- `cmd_step(store, client, profiles, now_ms=None)`: per symbol fetch from `last_kline_ms + 1h`; build aligned frames from all stored bars (the Wilder ATR seed depends on the first stored bar, so the stored history is never trimmed); `daily_table` once per step (row of day d depends on days ≤ d only); then per profile, per new hour `t`: `with store.transaction(): engine.process(...); save state`. An exception rolls back the hour and stops the step.
- Unrealized R in `status` = `(net_qty × Close_last − entry_cost) / r_unit`.
- Paper fills are modelled at the bar open (entry, gap stop) or the stop price (intra-bar stop), as in the backtest; a 00:00 entry is written when the 00:00 bar has closed (next `step` after 01:00 UTC).

## Docs
`docs/ARCHITECTURE_DB_AND_INFRA.md` section 5: commands, schedule (`step` at minute 1 to 5 of every hour; a missed hour is caught up), files, graduation checks before any live discussion.
