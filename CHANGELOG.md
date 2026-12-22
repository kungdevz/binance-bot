# Change log

All notable changes to this project. Newest first. IDs (F1, D1, …) refer to
`.kiro/specs/stabilize-and-deploy/design.md`.

Format per entry: what changed, why, files, verification.

---

## [Unreleased] – 2026-12-22 – Phase 1: engine and backtest correctness

Base commit: `5438513`. Branch `feat/dynamodb-phase1-fixes`, pushed to GitHub `origin` (not merged). D1 and D2 confirmed by the user on 2026-12-22.

### Behavior changes (backtest results are different)
Backtest numbers before and after the fixes are **not comparable**: the old engine computed indicators from stale history and mis-counted equity. Same CSV (`BNBUSDT_1h.csv`, 1400 traded bars, BNB 760 → 443), same parameters (capital 1000, 10 levels, ATR × 1.0, reserve 0.3):

| Metric | Before (HEAD engine) | After |
|---|---|---|
| Spot BUY / SELL records | 44 / 45 | 160 / 171 |
| Futures rows | 8, all left `OPEN` | 14, all `CLOSED` with PnL |
| Engine equity at end | 647.89 (futures wallet missing) | 903.43 |
| Equity counted independently (all wallets) | 945.11 | 903.43 (matches engine) |
| First equity snapshot | 699.86 (should be ≈ 1000) | 999.86 (= 1000 − 0.136 fee) |
| Spot SELL record price | entry price | sell price |
| Realized grid PnL | −45.30 | −90.37 |

Strategy profitability was not a Phase 1 goal; these numbers are a baseline for later tuning.

### Fixed
- **F1 – Backtest history never grew.** Each bar now gets a rolling window of the previous `BACKTEST_HISTORY_BARS` rows (default 250), ending at the previous bar. Before: the first 100 rows were reused for every bar.
  Files: `grid_bot/backtest_strategy.py`.
- **F2 – Live indicator history was reversed.** DB history (newest-first) is now sorted oldest-first, and a stored copy of the current bar is dropped before TR/ATR/EMA.
  Files: `grid_bot/base_strategy.py` (`_calc_atr_ema`).
- **F3 – Downtrend recenter fired on the same bar.** A pending recenter is now fulfilled only on a later bar and only with hedge PnL > 0. Before: hedge PnL was exactly 0 on the opening bar, which passed the `>= 0` check and sold all spot at the low.
  Files: `grid_bot/base_strategy.py` (`_manage_hedge_exit`).
- **F4 – Downtrend recenter repeated every bar.** `_maybe_recenter_grid` returns early while a recenter is pending. Before: it sold half of the remaining spot on every bar while the trigger held.
  Files: `grid_bot/base_strategy.py`.
- **D1 (confirmed)** – If the downtrend recenter opens no hedge, the bot keeps the current grid and sets no pending recenter. `_close_hedge` also clears any pending recenter so it cannot get stuck.
  Files: `grid_bot/base_strategy.py`.
- **F5 – Each hedge open was written twice.** `_io_open_hedge_short` (backtest and live) no longer writes the DB; the base class writes one row per leg. `create_hedge_open` retries with `order_id + 1` if two legs land in the same millisecond.
  Files: `grid_bot/backtest_strategy.py`, `grid_bot/live_strategy.py`, `grid_bot/base_strategy.py`, `grid_bot/database/future_orders.py`.
- **F6 – Hedge rows were never closed.** The hedge keeps a list of legs (`order_ids`); `_close_hedge` records the close for every leg with its own PnL before clearing state. `_io_close_hedge` no longer writes the DB with a fresh mock id and PnL 0.
  Files: `grid_bot/base_strategy.py` (`_ensure_hedge_ratio`, `_close_hedge`, `_record_hedge_close`), `grid_bot/backtest_strategy.py`, `grid_bot/live_strategy.py`.
- **F7 – Hedge PnL was counted twice in paper mode.** PnL now goes to the futures wallet only (`futures_available_margin += locked_margin + pnl`), not also to spot cash.
  Files: `grid_bot/base_strategy.py` (`_close_hedge`).
- **F8 – Equity ignored the futures wallet.** `_calc_equity` adds free margin + locked hedge margin + unrealized hedge PnL. `record_hedge_balance` uses the same equity; its `hedge_unreal` can no longer be undefined.
  Files: `grid_bot/base_strategy.py` (new `_calc_futures_wallet`, `_hedge_locked_margin`, `_hedge_unrealized`).
- **F9 – Paper rebalance sold spot without returning cash.** New `_paper_settle_sell` is used by every sell path (grid TP, recenter up/down/full, rebalance, emergency cut).
  Files: `grid_bot/base_strategy.py`.
- **F10 – Mock hedge sides were flipped.** Backtest opens with `SELL`, closes with `BUY`; a failed open returns `None`.
  Files: `grid_bot/backtest_strategy.py`.
- **F11 – Backtest read balances from shared DB rows.** Backtest `_io_refresh_balances` is a no-op; in-memory capital is the source of truth.
  Files: `grid_bot/backtest_strategy.py`.
- **F12 / D2 (confirmed) – Backtest runs polluted each other.** A backtest clears its own tables at start when `BACKTEST_RESET=true` (default), and only tables whose prefix starts with `backtest`. To keep a run for comparison, give it its own prefix (e.g. `DYNAMODB_TABLE_PREFIX=backtest_atr15_`). New `BaseDynamoRepo.delete_all_items()`.
  Files: `grid_bot/backtest_strategy.py`, `grid_bot/database/base_database.py`.
- **F13 – Backtest SELL records stored the entry price and open time.** They store the sell price and bar time.
  Files: `grid_bot/backtest_strategy.py`.
- **F14 – Live `record_hedge_balance` always failed** (missing required `side`). Passes `side="N/A"`.
  Files: `grid_bot/live_strategy.py`.
- **F15 – The `logger` argument was ignored.** `BaseGridStrategy` uses it when given.
  Files: `grid_bot/base_strategy.py`.
- **F16 – Wall-clock / local time in records.** Grid rows use the bar time (UTC); `_snapshot_account_balance` uses UTC.
  Files: `grid_bot/base_strategy.py`.
- **F17 – Backtest config was hardcoded.** `app_runner.py` reads `INITIAL_CAPITAL`, `GRID_LEVELS`, `ATR_MULTIPLIER`, `RESERVE_RATIO` (old values as defaults).
  Files: `app_runner.py`.

### Tests
- **F0 harness:** `FakeStrategy` implements `_io_refresh_balances` and has the missing attributes (`util`, `pending_recenter`, recovery and hedge settings). `FakeAccountBalance.insert_balance_with_type` accepts `side`. `FakeOhlcvData.get_recent_ohlcv` returns newest-first like the real repo. Added `tests/__init__.py`.
- **Stale tests fixed:**
  - `test_spacing_size.py` now targets `SpacingCalculator`.
  - The balance-refresh test calls `_refresh_balances_from_db_snapshot`.
  - The live sync test sets `symbol` / `symbol_future`.
  - The insufficient-capital test respects the 5 USDT minimum order.
  - The reversal-cut test uses losses below the SL/MAX_LOSS thresholds.
  - The recenter tests seed an indicator row and use a real drift trigger.
- **New `tests/test_phase1_fixes.py`:** 17 regression tests covering F1–F14 and F16, D1, and pending-clear on close. Each one fails when run against the HEAD strategy files (`base_strategy.py`, `backtest_strategy.py`, `live_strategy.py`) and passes now. The F14 test uses an autospec of the real `AccountBalance`, so it catches signature mismatches the fake would hide. F15 and F17 have no dedicated test.
- Result: **37 passed** (baseline: 20 of 20 failed).

### Verification
- `pytest`: 37 passed.
- Local backtest on the host against DynamoDB Local: no ERROR lines; equity invariants hold (table above).
- Container backtest (`podman-compose run --rm bot`) run twice: exit 0, 0 errors, 160 buys, 12 hedge closes both times. Run 2 log shows the reset of run 1's tables (e.g. `backtest_ohlcv_data: deleted 1400 items`).

### Known limitations (unchanged on purpose)
- Fills use the bar close only (D3). Spot sell fee is 0 while buy fee is 0.1%. Spacing changes do not rebuild grid prices.
- Emergency partial cut still settles paper cash even if the sell call raised (live-only impact; Phase 2).
- Live mode: all Phase 2 items (order parsing, fill tracking, precision, persistence, WebSocket runner) are still open.

---

## [Unreleased] – 2026-12-22 – Phase 0: DynamoDB and local podman stack

### Changed
- **MySQL → DynamoDB.** All repos in `grid_bot/database/` rewritten on boto3 with the same public methods and return shapes. New `BaseDynamoRepo` (shared resource, table prefix, optional auto-create, Decimal conversion, query/scan/batch helpers).
  Table keys:
  - `grid_state`: `symbol` / `grid_key` (`<group_id>#<price>`). `save_state` is now a real upsert; before, there was no unique key.
  - `ohlcv_data`: `symbol` / `timestamp`.
  - `spot_orders`: `order_id`, plus GSIs on `grid_id` and `symbol`.
  - `futures_orders`: `order_id` (N), plus a GSI on `symbol`.
  - `account_balance`: `account_key` / `record_id` (monotonic).
  - `logs`: `log_date` / `log_id`.
  New env vars: `DYNAMODB_ENDPOINT_URL`, `DYNAMODB_TABLE_PREFIX`, `DYNAMODB_AUTO_CREATE`, `AWS_REGION`. Removed: `DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `DB_PORT`, `DB_POOL_SIZE`.
- **`requirements.txt`** reduced to 6 runtime packages. The old file listed every package twice, was missing the MySQL driver, and included Jupyter. Dev/notebook packages moved to `requirements-dev.txt`.
- **README:** database, env and local stack sections updated.

### Added
- `Containerfile` (python:3.12-slim, arm64, non-root uid 10001, optional `--secret id=ca` for TLS-intercepting proxies; the CA is not stored in the image).
- `compose.yaml` (DynamoDB Local with a persistent volume + bot in backtest mode, tables prefixed `backtest_`).
- `.containerignore`.
- `.kiro/steering/` (`product.md`, `tech.md`, `structure.md`) and `.kiro/specs/stabilize-and-deploy/` (`requirements.md`, `design.md`, `tasks.md`).

### Verification
- Every repo method checked against DynamoDB Local (upserts, ordering, deletes, unique `order_id`, NaN handling, logger).
- Container backtest: 1400 bars in ~20 s, exit 0, rows written to every table.
