# T3 – Two-vault ledger, session and metrics: design
Section T3 of [trend-following-v1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
Status: done (2026-12-30).

## Files
- `ledger.py`: `Ledger` (`c_op`, `w_cf`, `pending`, cost basis, coin counters, totals), `accrue_hour`, `settle_month`, `open_trade`, `close_trade`, `book_gap`, `coin_gap`.
- `session.py`: `TrendV1Session(cfg, filters=None).run(frames, daily=None)` returns `RunResult` (`tel` DataFrame, `trades`, `events`, `skips`, `errors`, `ledger`, config hash). `align_frames`. `daily` is an optional `{symbol: daily_table-like frame}` used by tests to script signals; real runs compute `daily_table` per symbol.
- `metrics.py`: `run_metrics(result, frames=None, score_from=None)`, `buy_and_hold`, `gates`.
- `position.py` (T2 file) is split into `fill`, `gap_check` and `intrabar_check` so the session can run the three phases across symbols. `enter` and `on_bar` keep their T2 behaviour. `config.py`: portfolio mode accepts 3 or 4 coins, `C_0 = 10,000 * coins`.

## Decisions
- T3-A1: pending Earn interest is outside `E_op` and `E_total` until settled. At the end of a run the last partial month stays pending (conservative; it is in the book identity).
- T3-A2: no cash cap on the bonus sweep: `0.5 * pi_net < net_proceeds <= C_op` always.
- T3-A3: marks are `Open_t` for phases 1 to 4 and `Close_t` for the close; entry-bar information (`High`/`Low`) is not used before the entry is sized. Entries use `Position.fill` first and the intra-bar test later, so cash freed by an intra-bar exit of another coin is not available to a later entry of the same open.
- T3-A4: 3-coin `w_max` stays 0.25 (the 1/3 option is not enabled; changing it needs a user decision).
- T3-A5: gates 1, 3, 4 use the thresholds of the matching cost; gate 2 uses the base run only; gate 5 uses both runs.
- T3-A6: metrics span: `years = (last bar time + 1h - first scored bar time) / 365 days`. Start equity is `C_0` without `score_from`, else `E_total` of the last bar before it. MDD starts from that start value. `time_in_market_pct` is 0 to 100. `profit_factor` is `inf` with wins and no losses and 0.0 with no trades; `calmar_ratio` is `inf` when MDD is 0 and CAGR > 0, else 0.0 when MDD is 0.
- T3-A7: buy-and-hold: `C_0` split equally over the coins at the first scored open, no fees, no rebalance; CAGR and MDD of that value on closes.
