# Architecture: database and infrastructure for spot trend-following on Binance TH

Scope: how the `trend_v1` / `trend_v2` bot would persist state and run on Binance TH (`https://api.binance.th`). Design only. No live code, no exchange call, no deployment exists. Rollout still needs unit tests green, a validated backtest, paper mode, and then explicit user approval for anything authenticated or live (`.kiro/steering/product.md`).

The Binance TH facts below come from the project brief of 2026-12-30. Re-check each of them against the current Binance TH terms before the first live order.

## 1. Binance TH rules that shape the design

| Topic | Rule | Design consequence |
|---|---|---|
| Products | Spot only: no Futures, no Margin, no Earn | No shorting, no leverage, `r_earn = 0.0`. Idle cash is plain USDT. |
| Fee, `Crypto/USDT` | 0.10% per side, VAT inclusive | `taker fee` input of the backtest (`TAKER_FEE`) stays 0.10%. |
| Fee, `/THB` pairs | 0.25% per side | Execute in `/USDT` pairs. |
| Fee asset | Deducted from the asset received. A buy of 1.000 BTC leaves 0.999 BTC. | `positions.gross_qty_coin` vs `net_qty_coin`. Exit orders use `sellable_qty(net_qty, step)`, so a sell never exceeds the wallet (`Insufficient Balance`). A sell fee comes out of USDT. |
| `USDC/USDT` | 0% promotional fee | Promo may end. Not used by the strategy. |
| Customer Profiling tiers | S: 50,000 THB/day, M: 200,000 THB/day, L: higher. Limits apply to daily crypto withdrawals. | Plan `W_cf` payouts under the daily limit of the account's tier. |
| First deposit | 24 h lock after the first deposit | Fund the account at least 24 h before the first live day. |
| Face scan | Required above 50,000 THB | Manual step. The bot never automates it. |
| Bank withdrawal | 20 THB fee per withdrawal | Batch `W_cf` withdrawals (monthly or per threshold), not per sweep. |
| Tax | Capital gains on crypto exempt 2025 to 2029 | No tax lots in the DB. Keep `positions` and `orders_log` for records. |

## 2. Database (`grid_bot/db/trend_store.py`)

SQLite, standard library only, one file (default `data/trend_bot.db`, gitignored). `PRAGMA journal_mode = WAL`, `foreign_keys = ON`, `user_version` = schema version (the code refuses a newer database). All timestamps are UTC ISO-8601 text (`2026-01-05T00:00:00Z`, `utc_iso()` converts ICT and naive values).

| Table | Key | Purpose |
|---|---|---|
| `vault_snapshots` | `id` | `C_op`, `W_cf`, `E_op`, `E_total`, `I_op` per evaluation. `high_water_mark_usdt` = max(previous mark, `W_cf`): never falls, even after a payout. |
| `positions` | `position_id` | One open position per strategy and symbol (`LONG_TREND` or `CLOSED`). Entry, `gross_qty_coin`, `net_qty_coin`, `r_unit`, `atr_entry`, `peak_price`, `stop_price` (only ratchets up), `slot_weight`, exit fields, `pi_net`, `r_multiple`, `swept_w_cf_usdt`, `exit_reason`. |
| `signal_snapshots` | `id`, unique (`strategy_id`, `symbol`, `eval_ts_utc`) | Indicator values, rank, eligibility, target weight and queued action of each evaluation. A re-run of the same bar replaces the row. |
| `orders_log` | `client_order_id` | Idempotent: a retry or replay is an upsert. Later writes update exchange id, fills, fee and status only. A final status (`FILLED`, `CANCELED`, `REJECTED`, `EXPIRED`) is never overwritten. `mode` is `PAPER` or `LIVE`. |

Restart: `TrendStore.load_state(strategy_id)` returns the last vault snapshot, the high-water mark, open positions and unfinished orders. On start the bot reconciles them with the exchange (open orders, balances) before it acts. Exchange state wins; a mismatch stops the bot and raises an alert.

Out of scope here: wiring the store into `TrendV1Session` (a backtest keeps its in-memory ledger), migrations beyond schema version 1, multi-process writers (one bot instance per symbol set, as in the safety rules).

## 3. Execution architecture

```
scheduler (UTC)  -->  evaluate (daily bar) --> queue actions --> order manager --> Binance TH REST
                              |                                        |
                         signal_snapshots                         orders_log, positions, vault_snapshots
hourly watchdog (1h)  -->  check stop orders alive, balances match DB, API reachable, mode flag
```

- **Daily schedule.** The backtest decides on a completed UTC day and trades at the next 00:00 UTC open. In production: a preview at 23:05 UTC (information only, no orders; the day is not complete) and the decision at 00:00:05 UTC (07:00 ICT), with the day's candle complete. Entries are MARKET orders. For weekly strategies (`trend_v2`) the same job runs on Monday 00:00 UTC.
- **Stops.** Each open position has a native exchange-side `STOP_LOSS_LIMIT` sell sized with `sellable_qty(net_qty_coin, step)`. At each daily evaluation the bot cancels and replaces it at the new ratcheted stop (the backtest checks stops hourly with gap fills; the exchange-side order covers the hours between runs).
- **Hourly watchdog.** Lightweight, read-only unless a safety rule trips: confirms that every open position has a live stop order, that DB and exchange balances agree, and that the API answers. It never opens positions.
- **Order identity.** `client_order_id` = `<strategy>-<symbol>-<eval date>-<action>`, so a restarted job cannot place the same order twice.
- **Paper / shadow mode (`mode = 'PAPER'`).** Binance TH has no testnet. Paper mode reads public order books and klines from `api.binance.th` (no key), fills simulated orders at the touch price with the fee and slippage assumptions of the backtest, and writes the same tables with `mode = 'PAPER'`. Live mode (`LIVE`) is a separate switch that needs explicit user approval.
- **API key.** Permissions `Read + Spot Trading` only, withdrawal disabled, static IPv4 whitelist. Keys come from the environment or a secret store; never from files in the repo, never logged.
- **Hosting (not decided).** Any single always-on host with a static IPv4 address works. Containers or AWS are an option, not a requirement; the former Dockerfile and compose files belong to the archived grid bot (`archive/grid_era/code/`). Only one instance may run.

## 4. Open decisions (need the user)

1. Host and static IP (home server, VPS or cloud).
2. Withdrawal batching rule for `W_cf` (monthly or threshold) given the 20 THB fee and the daily tier limit.
3. Whether to keep the stop replacement at the daily run only, or also from the hourly watchdog.
4. Alert channel (LINE, e-mail, Telegram) for stop-order and balance mismatches.
