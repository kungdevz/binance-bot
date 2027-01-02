# Architecture: database and infrastructure for spot trend-following on Binance TH

Scope: how the `trend_v1` / `trend_v2` bot would persist state and run on Binance TH (`https://api.binance.th`). Design, plus a read-only paper runner (section 5) that calls only public market-data endpoints. No live code, no authenticated exchange call, no deployment exists. Rollout still needs unit tests green, a validated backtest, paper mode, and then explicit user approval for anything authenticated or live (`.kiro/steering/product.md`).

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

Out of scope here: wiring the store into `TrendV1Session` (a backtest keeps its in-memory ledger), migrations beyond schema version 2 (version 2 adds `klines_1h`, `paper_state` and the `signal_snapshots` columns `channel_high`, `channel_low`, `efficiency_ratio`; a version-1 file upgrades in place), multi-process writers (one bot instance per symbol set, as in the safety rules).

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
- **Paper / shadow mode (`mode = 'PAPER'`).** Binance TH has no testnet. Paper mode reads public klines from `api.binance.th` (no key), fills simulated orders at the bar open or stop price with the fee and slippage assumptions of the backtest (fee taken in the base coin on a buy), and writes the same tables with `mode = 'PAPER'`. Implemented for `trend_v1` in section 5. Live mode (`LIVE`) is a separate switch that needs explicit user approval.
- **API key.** Permissions `Read + Spot Trading` only, withdrawal disabled, static IPv4 whitelist. Keys come from the environment or a secret store; never from files in the repo, never logged.
- **Hosting (not decided).** Any single always-on host with a static IPv4 address works. Containers or AWS are an option, not a requirement; the former Dockerfile and compose files belong to the archived grid bot (`archive/grid_era/code/`). Only one instance may run.

## 4. Open decisions (need the user)

1. Host and static IP (home server, VPS or cloud).
2. Withdrawal batching rule for `W_cf` (monthly or threshold) given the 20 THB fee and the daily tier limit.
3. Whether to keep the stop replacement at the daily run only, or also from the hourly watchdog.
4. Alert channel (LINE, e-mail, Telegram) for stop-order and balance mismatches.

## 5. trend_v1 paper / shadow runner (`grid_bot/tools/trend_v1_paper.py`)

Spec: `.kiro/specs/trend-v1-paper/`. Read-only: `GET https://api.binance.th` `/api/v1/time`, `/api/v1/exchangeInfo`, `/api/v1/klines` only (`grid_bot/core/binance_th_public.py` refuses any other path; no key, no signature). Symbols `BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT`, portfolio mode, 40,000 USDT per profile. Two profiles in one database file, keyed by `strategy_id`:

| Profile | `strategy_id` | `risk_per_trade` | `w_max` | Config hash |
|---|---|---|---|---|
| `r10` | `trend_v1_r10` | 0.01 | 0.25 | Same as the studied 4-coin portfolio config |
| `r20` | `trend_v1_r20` | 0.02 | 0.35 | New; forward data only |

### Commands (repo root)
```
export PYTHONPATH=.
export REQUESTS_CA_BUNDLE=<CA bundle>        # only behind a TLS-inspecting proxy
UV="uv run --no-project --python 3.12 --with pandas --with numpy --with requests"
$UV python -m grid_bot.tools.trend_v1_paper init   --db data/trend_paper.db --profile both --capital 40000 --warmup-days 130
$UV python -m grid_bot.tools.trend_v1_paper step   --db data/trend_paper.db              # minute 1 to 5 of every UTC hour
$UV python -m grid_bot.tools.trend_v1_paper status --db data/trend_paper.db              # offline
```
(On zsh use `${=UV}` or write the command out; on PowerShell set `$env:PYTHONPATH = "."`.)

- `init` stores at least 130 complete UTC days of closed 1h bars and the live `exchangeInfo` filters, then creates each profile flat. Warm-up bars are never traded or evaluated. Re-running `init` with the same config is a no-op.
- `step` fetches the bars closed since the last stored bar (the open hour is never used), then processes every new hour that all 4 symbols have, in the `TrendV1Session` order: gap stop, queued 00:00 UTC entries, intra-bar stop and peak, month-end Earn (zero), 23:00 UTC ratchet and signal queue, `+3R` sweep of 50% of `Pi_net` to `W_cf`. Each hour is one transaction with its conservation check (book and coin gaps <= 1e-9, `C_op >= 0`, `W_cf` never falls, DB positions equal engine positions); a failure rolls the hour back and stops with exit code 2. A missed hour, a crash or a reboot is caught up by the next `step`; a repeated `step` in the same hour does nothing.
- Fills are modelled, not observed: entry and gap stop at the bar open, intra-bar stop at the stop price, 2 bps slippage. A 00:00 entry is written once the 00:00 bar has closed. Buy fee 0.10% in the base coin (`net_qty_coin = gross_qty_coin x 0.999`); a sell is floored to `stepSize` and pays 0.10% in USDT; the leftover dust is sold with the next exit.
- Schedule (cron runs `/bin/sh` with a minimal `PATH`, so use absolute paths; minute 5 of every hour, any host time zone):
  `5 * * * * cd <repo> && PYTHONPATH=. REQUESTS_CA_BUNDLE=<CA bundle> /opt/homebrew/bin/uv run --offline --no-project --python 3.12 --with-requirements requirements.txt python -m grid_bot.tools.trend_v1_paper step --db data/trend_paper.db >> data/paper_step.log 2>&1`
  Drop `REQUESTS_CA_BUNDLE` on a host without a TLS-inspecting proxy, and `--offline` on a host whose uv cache does not yet hold the pinned packages. Exactly one runner per database file.
- Schema check after `init`: `sqlite3 data/trend_paper.db "PRAGMA user_version;" "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('klines_1h','paper_state');" "SELECT name FROM pragma_table_info('signal_snapshots') WHERE name LIKE 'channel_%' OR name = 'efficiency_ratio';"` prints `2`, both tables and the three columns.

### Deployment: GitHub Actions (chosen by the user 2026-12-30)
- Workflow `.github/workflows/paper_runner.yml`: `cron: "5 * * * *"` plus `workflow_dispatch`, Python 3.12, `pip install -r requirements.txt` (pip cache), `step` then `status`, `permissions: contents: write`, `concurrency: paper-runner` (`cancel-in-progress: false`).
- Code freeze (user decision 2026-12-30): the workflow checks out the code of branch `feature/binance-th-paper`, not `main`. Start version: tag `trend-v1-paper-v1.0`. Fixes during the 90-day test go to that branch only, each with a `CHANGELOG.md` entry and a new tag (`trend-v1-paper-v1.1`, ...); a fix that changes a profile's config hash is refused by `step`. `main` takes new work freely. GitHub reads the workflow file from `main` for the schedule, so a change to `.github/workflows/paper_runner.yml` is made on the paper branch first and then copied to `main`.
- State: branch `paper-state` holds `trend_store.db` and `dashboard.txt` in a single commit that each successful run replaces (force push), so `main` never gets database commits and history does not grow. A failed run leaves `paper-state` unchanged. Never push to `paper-state` by hand.
- Local copy: `sh scripts/fetch_paper_state.sh` (writes `data/paper-state/`), or by hand: `git fetch origin +paper-state:refs/remotes/origin/paper-state && git show origin/paper-state:dashboard.txt` and `git show origin/paper-state:trend_store.db > data/paper-state/trend_store.db`.
- E-mail (`dawidd6/action-send-mail@v3`, `smtp.gmail.com:465`): an HTML report (`trend_v1_paper report`: summary per profile, accounts side by side, last 24 h trades, open positions with stop distance and unrealized R, entry signals with distance to breakout, graduation progress) with a subject that carries equity and change per profile; `dashboard.txt` is the plain-text part. The trade list and the change figure cover the period since the previous report (`last_report_ts.txt` on `paper-state`), not a fixed 24 hours, so nothing is skipped or repeated whatever time GitHub starts the run. A second trigger `10 0 * * *` (00:10 UTC = 07:10 Thailand, just after the daily candle closes at 00:00 UTC) is added to the hourly one. Sent on the first run of each UTC day (marker `last_report_date.txt` on `paper-state`, written after a successful send) and on every manual run; an alert with `step.log` on any failure. Observed 2026-12-30 to 2027-01-02: GitHub starts scheduled runs every 4 to 8 hours instead of hourly, so `step` often processes several hours per run; the daily report therefore cannot depend on a run in a fixed hour (v1.0 did, and skipped most days).
- Do not run the local cron of the previous paragraph at the same time: one runner per state.

Setup checklist:
1. Gmail: turn on 2-Step Verification, create an App Password (Google Account → Security → App passwords).
2. Repository → Settings → Secrets and variables → Actions → New repository secret: `MAIL_USERNAME` (full Gmail address), `MAIL_PASSWORD` (the 16-character App Password), `MAIL_TO` (recipient, comma-separated for several).
3. Repository → Settings → Actions → General: Actions permissions "Allow all actions and reusable workflows" (or allow `actions/*` and `dawidd6/action-send-mail`); Workflow permissions "Read and write permissions"; Save.
4. Actions tab → `paper-runner` → Run workflow (branch `main`). Check the "Paper step" log: `{"trend_v1_r10": N, "trend_v1_r20": N}` means `api.binance.th` answers GitHub runners; `ERROR: ... HTTP 403` / `451` or a timeout means it does not (then this deployment cannot work and a host decision is needed). Then check the new `paper-state` commit and the report e-mail.

### Graduation checks (all needed before any live discussion; thresholds approved by the user 2026-12-30)
1. Runtime: at least 90 consecutive days of hourly `step` with no error exit and `n_bars` equal to the hours elapsed since `start_ts_utc`, less exchange-wide gaps.
2. Accounting: zero conservation failures; `W_cf` high-water mark equals the sum of `swept_w_cf_usdt`; every `orders_log` row is `FILLED`, `mode = 'PAPER'`, and pairs with a position.
3. Data: spot-check at least 5 stored bars per symbol against the Binance TH chart; no duplicate or out-of-order bar in `klines_1h`.
4. Behaviour: each profile (`trend_v1_r10` and `trend_v1_r20`) has at least 8 closed positions; every entry follows a 23:00 UTC `signal_snapshots` row with `eligible = 1` and fills at the next 00:00 bar; no stop ever moves down.
5. `r20` vs `r10`: compare drawdown of `E_total` and the R-multiple spread on the same bars. Choosing `r20` for live is a new line: it needs its own PLAN with the paper span declared out-of-sample before the comparison is read.
6. Review: the user reviews the performance (`status`, `vault_snapshots`, closed `positions`) and the conservation / error log of the whole span before graduation.
7. Live is a separate change: native exchange-side `STOP_LOSS_LIMIT` orders, reconciliation and the API key rules of section 3, with explicit user approval (`.kiro/steering/product.md`).
