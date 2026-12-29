# Design: Stabilize the grid bot and deploy to AWS ECS Fargate

Requirements: #[[file:.kiro/specs/stabilize-and-deploy/requirements.md]] · Tasks: #[[file:.kiro/specs/stabilize-and-deploy/tasks.md]] · Change log: #[[file:CHANGELOG.md]]

Status: **Phase 1 accepted 2026-12-22. Phase 2 code complete 2026-12-22**; the authenticated testnet run (≥ 24 h with restart) is pending testnet API keys. Branch `feat/dynamodb-phase1-fixes`.

### Phase 2 implementation status

| ID | Item | Status | Tests (`tests/test_phase2_live.py`) |
|---|---|---|---|
| L1 | Order parsing without KeyError | Done | `test_l1_*` (2) |
| L2 / D10 | Market orders, positions from fills, failed/partial sells | Done | `test_d10_*`, `test_l2_*` (3), `test_dust_remainder_dropped` |
| L3 | Precision, min notional, futures symbol | Done | `test_l3_*`, `test_futures_symbol_resolves_to_linear` |
| L4 | State persistence + reconcile | Done | `test_l4_*`, `test_on_bar_persists_state`, `test_reconcile_*` (2) |
| L5 | WebSocket runner, backfill, gaps, SIGTERM | Done | `test_l5_*` (3), `test_timeframe_ms` |
| L6 / D4 | Budget clamp, order-size cap | Done | `test_l6_*`, `test_d4_*`, `test_live_requires_initial_capital` |
| L7 | Balance throttle | Done | `test_l7_*` |
| L8 | Hedge from real fills, close failure keeps hedge | Done | `test_l8_*` |
| L9 / D11 | `BINANCE_ENV` + `ALLOW_MAINNET` | Done | `test_d11_env_guard` |
| L10 | `LOG_SINK` | Done | `test_l10_*` |
| L11 | Emergency cut keeps position on failure | Done | `test_l11_*` |
| – | Authenticated testnet run ≥ 24 h with restart | **Handed off** to another machine (`docs/TESTNET_RUNBOOK.md`; read-only `preflight` + `status` tools, `bot-live` compose service) | – |

Phase 2 implementation notes:
- `on_bar` is a thin wrapper: it sets `_current_bar_ts`, runs `_on_bar`, and always calls `_persist_state()` (no-op outside live).
- `_settle_sell` (renamed from `_paper_settle_sell`) updates the budget in all modes; live budget is clamped at use time, not overwritten by balance refreshes.
- Verified on the public testnet: spot and futures min notional 5 USDT, step 0.001 spot / 0.01 futures; `BNB/USDT` futures resolves to `BNB/USDT:USDT` (swap, linear).
Last updated: 2026-12-22

## 0. Implementation status

| ID | Fix | Status | Test |
|---|---|---|---|
| F0 | Test harness | Done | whole suite: 37 passed |
| F1 | Rolling backtest history | Done | `test_f1_backtest_history_window_rolls` |
| F2 | DB history oldest-first, drop current bar | Done | `test_f2_*` (2) |
| F3 | Pending recenter only on later bar, PnL > 0 | Done | `test_f3_pending_recenter_not_fulfilled_on_opening_bar` |
| F4 | No second recenter while pending | Done | `test_f4_no_second_recenter_while_pending` |
| D1 | No hedge → keep grid, no pending (confirmed) | Done | `test_d1_no_pending_when_no_hedge_opened` |
| F5 | One DB row per hedge leg | Done | `test_f5_f6_one_row_per_leg_and_all_legs_closed_with_pnl` |
| F6 | Close every leg with own PnL | Done | same as F5 |
| F7 | Hedge PnL to futures wallet only | Done | `test_f7_hedge_pnl_goes_to_futures_wallet_only` |
| F8 | Equity includes futures wallet | Done | `test_f8_equity_includes_futures_wallet` |
| F9 | Shared `_paper_settle_sell` | Done | `test_f9_rebalance_settles_paper_cash` |
| F10 | Mock hedge sides, open error → None | Done | `test_f10_backtest_mock_hedge_sides` |
| F11 | Backtest balance refresh no-op | Done | `test_f11_backtest_refresh_keeps_in_memory_capital` |
| F12 / D2 | Reset `backtest*` tables at run start (confirmed) | Done | `test_f12_reset_only_backtest_prefixed_tables` |
| F13 | Backtest SELL record price/time | Done | `test_f13_backtest_sell_record_uses_sell_price_and_bar_time` |
| F14 | Live `record_hedge_balance` passes `side` | Done | `test_f14_live_record_hedge_balance_matches_repo_signature` |
| F15 | Honor `logger` argument | Done | none (one-line change) |
| F16 | Bar time (UTC) in grid rows / snapshots | Done | `test_f16_grid_rows_use_bar_time_utc` |
| F17 | Backtest config from env | Done | none (config only) |
| F18 | Close a naked hedge (no spot) with reason `NO_SPOT` (§2.7a) | Done | `test_f18_hedge_without_spot_is_closed`, `test_f18_hedge_with_spot_is_kept` |
| F19 | Downtrend recenter always ends with a grid at the current price (§2.7a); replaces D1 "keep grid" | Done | `test_f19a_*`, `test_f19b_*` (2) |
| F22 | `NO_SPOT` must not trust empty in-memory positions in live (confirm with the exchange balance) (§2.7b) | Done | `test_f22_*` |
| F23 | `_rebuild_after_dropped_pending` logs why ATR is missing instead of hiding it (§2.7b) | Done | `test_f23_*` |
| F24 | Report counters: honest names + rebuild total + log-format contract test (§2.7b) | Done | `test_f24_*` |
| F25 | Test coverage for every hedge exit path, recovery mode, spot-only, carry_all, exposure bound (§2.7b) | Done | `test_f25_*` |
| F21 | Failed hedge close (live) changes nothing else: no recovery check, no spot rebalance, pending recenter kept (§2.7a) | Done | `test_f21_*` (2) |
| F20 | Report: `hedge_open_pnl`, `cashflow_gap`, `hedge_naked_bars`, `down_half_sells`, `down_rebuilds_after_hedge` (§2.7a) | Done | `test_f20_open_hedge_closes_the_cashflow_gap` |

Implementation notes (details that differ from or add to the plan below):
- `hedge_position` now carries `order_ids: [{order_id, qty, entry}]`, one entry per scale-in leg. `order_id` still holds the latest leg for older callers.
- `_close_hedge` order: I/O close → paper wallet update → `_record_hedge_close(hedge=h)` → clear `hedge_position` → clear `pending_recenter` → balance snapshot.
- `FuturesOrders.create_hedge_open` retries up to 10 times with `order_id + 1` on `ConditionalCheckFailedException` (two legs in the same millisecond).
- `BaseDynamoRepo.delete_all_items()` added for the backtest reset.
- `FakeOhlcvData.get_recent_ohlcv` now returns newest-first like the real repo, so F2 is testable.
- Every regression test fails on the HEAD strategy files and passes after the fix (checked by running the new test file against a temporary copy with the HEAD versions).

## 1. Context

Done so far:
- MySQL replaced by DynamoDB (`grid_bot/database/*`). All repo methods verified against DynamoDB Local.
- Local stack: `Containerfile` (arm64, non-root) + `compose.yaml` (DynamoDB Local + bot). A 1400-bar BNB/USDT 1h backtest runs end to end in ~20 s with exit 0.
- Baseline unit tests: **20 of 20 fail**, all at `FakeStrategy()` construction (missing `_io_refresh_balances`).

A full read of the code found bugs that make backtest results untrustworthy and would crash or misbehave in live mode. This design fixes them in three phases:

| Phase | Goal | Exit criteria |
|---|---|---|
| 1. Fix (current) | Engine and backtest are correct; tests are a safety net | All unit tests green; each fix has a regression test; backtest re-run with sane accounting |
| 2. Live readiness | Live mode is safe on Binance testnet/demo | Testnet run for ≥ 24 h with no crash, orders tracked to fill, restart keeps state |
| 3. AWS | Run on ECS Fargate | Backtest task and testnet service run on Fargate; mainnet only after user approval |

## 2. Phase 1 – Fix engine / backtest correctness

### 2.1 Test harness first (F0)
Goal: make the existing tests run so they protect every later fix.

- `tests/fakes.py` `FakeStrategy`: implement `_io_refresh_balances` (no-op), add `util = Util()`, `pending_recenter = None`, `recovery_mode = False`, `recovery_drawdown_trigger_ratio`, `recovery_drawdown_exit_ratio`, `hedge_max_loss_ratio`, `hedge_min_hold_ms`, `futures_symbol`, matching `BaseGridStrategy.__init__` defaults.
- `FakeAccountBalance.insert_balance_with_type`: accept `side` like the real repo.
- Stale tests:
  - `test_spacing_size.py` calls `strategy.define_spacing_size`, which lives in `SpacingCalculator`. Point the test at `SpacingCalculator`; `prev_close` assertions move to the returned `close`.
  - `test_strategy_reads_available_capital_from_db` calls `_refresh_balances_from_db`; the method is `_refresh_balances_from_db_snapshot`. After F11 the backtest no longer reads balances from DB, so this test targets the snapshot helper directly.
- Add `tests/__init__.py` so `python -m unittest discover` also works.

### 2.2 Indicator correctness
**F1 – Backtest history never grows.** `BacktestGridStrategy._run` passes the fixed `df.iloc[:100]` to every bar, so ATR/EMA are computed from the first 100 rows + the current bar only.
Fix: pass a rolling window of the previous `HISTORY_BARS` rows (default 250, enough for EMA200 warm-up): `df.iloc[max(0, i - HISTORY_BARS):i]` for bar `i`.

**F2 – Live history is reversed.** `get_recent_ohlcv` returns newest-first; `_calc_atr_ema` appends the current bar after it, so TR/EMA run on a scrambled series.
Fix: in `_calc_atr_ema`, sort DB history by `timestamp` ascending and drop a row with the same timestamp as the current bar before concatenating. The repo keeps returning newest-first: `on_bar` and `_maybe_recenter_grid` call `get_recent_ohlcv(symbol, 1)` and take `iloc[-1]`, where order does not matter.

### 2.3 Recenter logic
**F3 – Downtrend "pending recenter" fires on the same bar.** `_recenter_downtrend` opens a hedge at `price`; the same bar `_manage_hedge_exit` sees `hedge_pnl == 0 >= 0` and immediately runs `_do_full_recenter`, selling all spot at the low.
**F4 – Downtrend recenter repeats every bar.** `_maybe_recenter_grid` does not check `pending_recenter`, so while the trigger holds it sells half of the remaining spot on every bar.

Fix:
- `_maybe_recenter_grid`: return early while `pending_recenter` is set.
- `_manage_hedge_exit` fulfils a pending recenter only when `timestamp_ms > pending_recenter["initiated_at"]` **and** `hedge_pnl > 0` (strictly positive).
- **Open decision D1:** what happens when a downtrend recenter could not open a hedge (no margin / notional too small)? Options: (a) clear `pending_recenter` and keep the old grid; (b) run `_do_full_recenter` on the next bar; (c) keep waiting until a hedge exists. Proposed default: (a).

### 2.4 Hedge persistence and accounting
**F5 – Each hedge open is written twice.** `_io_open_hedge_short` (backtest and live) calls `futures_db.create_hedge_open`, then `_ensure_hedge_ratio` calls `_record_hedge_open` again. With `order_id` = current ms and a uniqueness check, the second write can fail and leave `order_id=None`.
Fix: `_io_*` methods only talk to the exchange/mock and return the fill; the base class persists once via `_record_hedge_open`.

**F6 – Hedge rows are never closed.** `_close_hedge` sets `hedge_position = None` before `_record_hedge_close`, so the order id is lost; the fallback only matches `NEW`/`PARTIALLY_FILLED`, but hedge rows are `OPEN`. `_io_close_hedge` also closes by a fresh mock id and computes PnL as 0.
Fix: `_close_hedge` records the close (with the stored order id and computed PnL) before clearing state; `_io_close_hedge` no longer writes DB. Track all hedge order ids in `hedge_position["order_ids"]` (scale-ins create several rows) and close each. The symbol-wide fallback was **not** widened to `OPEN`: recenter paths also call `close_open_orders_by_group`, and matching `OPEN` there would mark a still-open hedge as canceled.

**F7 – Hedge PnL is counted twice in paper mode.** `_close_hedge` adds PnL to `available_capital` and to `futures_available_margin`.
Fix: spot and futures are separate wallets. Hedge PnL goes to the futures wallet only (`futures_available_margin += locked_margin + pnl`).

**F8 – Equity ignores the futures wallet.** `_calc_equity` = spot cash + reserve + spot value. The initial futures margin (30% of capital with defaults) and hedge PnL are missing.
Fix: equity = spot cash + reserve + spot market value + futures wallet (available margin + locked margin + unrealized hedge PnL). Used by `_snapshot_account_balance` and `record_hedge_balance`.

**F9 – Paper rebalance sells spot without returning cash.** `_rebalance_spot_after_hedge` sells positions but does not update `available_capital` / `realized_grid_profit` in paper mode.
Fix: same paper accounting as the other sell paths. Extract one helper `_paper_settle_sell(pos_or_qty, price)` used by every sell path (grid sell, recenter up/down/full, rebalance, emergency cut) so they cannot drift apart again.

**F10 – Mock hedge sides are flipped.** Backtest open uses side `BUY`, close uses `SELL`; open error returns `price` instead of `None`.
Fix: open = `SELL`, close = `BUY` (reduce-only); error returns `None`.

### 2.5 Backtest data isolation
**F11 – Backtest reads balances from shared DB rows.** `_refresh_balances_from_db_snapshot` reads the latest SPOT/FUTURES rows. Backtest never writes SPOT rows, so it can pick up rows from live or earlier runs.
Fix: backtest `_io_refresh_balances` is a no-op; in-memory capital is the source of truth (per product steering).

**F12 – Runs pollute each other.** `get_recent_ohlcv(symbol, 1)` returns the highest timestamp, which can belong to a previous run with later data; grids and positions from old runs are reloaded.
Fix: backtest clears its own tables (only when the prefix starts with `backtest_`) at the start of `_run`, controlled by `BACKTEST_RESET` (default `true`). **Open decision D2:** alternatively generate a unique prefix per run (`backtest_<yyyymmddHHMM>_`) and keep old runs for comparison. Proposed default: reset.

### 2.6 Order records and small correctness fixes
- **F13** Backtest `_io_place_spot_sell` records `price=position.entry_price` and `timestamp=opened_at`. Record `sell_price` and the bar `timestamp_ms`.
- **F14** Live `record_hedge_balance` calls `insert_balance_with_type` without `side` → TypeError (caught, nothing recorded). Pass `side="N/A"`.
- **F15** `BaseGridStrategy.__init__` ignores the `logger` argument. Use it when given.
- **F16** `_init_lower_grid` stores wall-clock dates; use the bar `timestamp_ms` (UTC). `_snapshot_account_balance` uses local time; switch to UTC like the rest.
- **F17** `app_runner.py` backtest hardcodes capital/levels/multiplier/reserve; read the same env vars as live (`INITIAL_CAPITAL`, `GRID_LEVELS`, `ATR_MULTIPLIER`, `RESERVE_RATIO`) with the current values as defaults.

### 2.7 Known limitations kept in Phase 1 (document, do not change)
- Fills use the bar close only (not high/low). Changing the fill model changes strategy results; decide separately (**D3**).
- Spot sell fee is 0 while buy fee is 0.1%.
- `_recalc_spacing_if_needed` changes `grid_spacing` (targets, drift checks) but does not rebuild grid prices.
- `_emergency_partial_cut` settles paper cash even when the sell call raised (live-only impact, moved to Phase 2).

### 2.7a Fixes found by the cash-flow check (2026-12-23, after Phase 1)
A cash-flow reconciliation of the research runs (`final_equity − capital` vs grid TP + forced exits + hedge + funding − buy fees + spot unrealized) closed to ±0.02 USDT for spot-only runs, but left gaps of up to −22.6 USDT in hedged runs. The gap was always an open short at block end. Tracing it found two engine bugs and one report gap. The user approved fixing them before further backtests.

**F18 – Naked hedge: a short with no spot is never managed.** `_process_hedge` returns early when `self.positions` is empty, before `_manage_hedge_exit`. If grid take-profits sell the last spot while a hedge is open (typical after a downtrend half-sell sized the hedge to 100% of the remaining spot), the short keeps running with no exit rule (no MAX_LOSS, TP, SL, REVERSAL_CUT). Its `pending_recenter` also never fires, and while it is set `_maybe_recenter_grid` returns early, so the grid is frozen too.
- Measured on the 69 research blocks, default `liquidate`, before the fix: 14/69 blocks have a naked hedge; 1,645 of 2,184 hedge-open bars (75%) have no spot; worst naked-hedge loss −37.8 USDT; 6 blocks end with a naked short (−46.3 USDT in total). `carry_all`: 0 blocks (it never sells all spot).
- Live impact: an unmanaged short on the exchange.
- Fix: in `_process_hedge`, before the early returns, when a hedge is open and net spot qty ≤ 0, close it with reason `NO_SPOT`. No recovery-mode logic (there is no spot drawdown).

**F19 – A downtrend recenter can leave the old grid, so the half-sell repeats.** The downtrend path sells half the spot, opens a hedge and sets `pending_recenter`; only `_manage_hedge_exit` fulfilling it (hedge PnL > 0) rebuilds the grid. The old grid stays in place when:
  (a) no hedge could be opened (D1 path: "keep current grid"), or
  (b) the hedge closes another way first (MAX_LOSS, TP, SL_REVERSAL, REVERSAL_CUT, NO_SPOT), which clears `pending_recenter`.
  Then the same trigger fires on the next bar and sells half of the remaining spot again (seen in the trace: half-sell 02:00, MAX_LOSS 03:00, half-sell again 04:00). This is the F4 repeat through the paths F4 did not cover. Spot-only mode already rebuilds in case (a) (`_rebuild_grid`, R9).
- Fix: a downtrend recenter always ends with a grid at the current price.
  - (a) no hedge opened → `_rebuild_grid(reason="RECENTER_DOWN_NO_HEDGE")` in all modes (replaces D1 "keep current grid").
  - (b) a hedge exit that drops a pending recenter → `_rebuild_grid(reason="RECENTER_DOWN_HEDGE_<exit>")` at that bar's price, after the exit's own actions (rebalance, recovery check).
  - Positions are kept; the rebuild sells nothing. Alternative considered: run `_do_full_recenter` (sells all spot) when the hedge exit was profitable (TP). Not chosen: it adds sells at the low; the rebuild is the smaller change and matches D1/R9.

**F20 – Report attribution misses the open hedge.** `backtest_report._metrics` counts only closed hedges in `hedge_pnl`. Equity (and the return) already include the open short, so returns were correct; only the PnL split did not add up.
- Fix: add `hedge_open_pnl` (unrealized PnL of the open short at the last bar), `cashflow_gap` (`final_equity − capital − sum of parts`, expected ≈ 0) and `hedge_naked_bars` (bars with a hedge open and no spot; expected 0 after F18).

**F21 – A failed hedge close still ran the exit's follow-up actions** (found by the `grid-reviewer` agent; live only, older code). `_close_hedge` keeps the hedge when the exchange rejects the close, but the MAX_LOSS / SL_REVERSAL / REVERSAL_CUT branches still ran the recovery check and cleared `pending_recenter` (re-enabling the repeated half-sell while the short stays open), and the TP branch sold spot against a hedge profit that was never realized. Fix: after each `_close_hedge` in `_process_hedge` / `_manage_hedge_exit`, return if the hedge is still open; the exit is retried next bar. Backtest closes do not fail, so backtest results are unchanged.

Verification: one regression test per fix with the fakes; full suite green; re-run the hedged research variants on the same 69 blocks and report before/after per variant, with F18 alone measured on the default first.

Results (2026-12-23):
- `pytest`: 106 passed (incl. F21). Each new F18/F19 test fails on the previous engine (checked with `git stash`).
- 483 + 115 + 69 placebo reruns, 0 errors, max |`cashflow_gap`| 0.00 USDT, 0 naked-hedge bars (before: gaps up to −22.6 USDT, 1,645 naked bars).
- F18 alone, default `liquidate`: mean −2.25% → −2.31% (55/69 blocks identical); 20 `NO_SPOT` closes replace the unmanaged shorts.
- F18 + F19, default `liquidate`: mean −2.25% → −2.24%, median −1.63% → −1.53%, drift −2.21% → −1.83%, but down blocks −4.61% → −5.05% and the worst block −8.61% → −10.69% (ETHUSDT t12, −38.9% crash).
- Why F19 costs in crashes: the old frozen grid sat far above the price after the hedge was stopped, so the bot stopped buying (an accidental stay-out). The rebuilt grid buys again in the falling market and the next downtrend trigger half-sells again (`liquidate`, worst block: forced exits −61 → −86 USDT, buys 88 → 98). A deliberate cool-down after a downtrend recenter would be a separate, opt-in strategy option; it is not part of this fix.
- Per-variant numbers: `reports/hedge-tp2-fixed/before_after.md`, `reports/footprint-tp2-bnb-fixed/before_after.md`, `CHANGELOG.md`.

### 2.7b Follow-ups from the `grid-reviewer` review of F18–F21 (2026-12-23)
The reviewer found no blocking issue. Its findings are recorded here before any code change. None changes backtest results (backtest hooks keep their old behavior), so no backtest rerun is needed.

**F22 – `NO_SPOT` in live can close a valid hedge.** F18 closes a hedge when `self.positions` is empty. In live, positions come from DynamoDB state and `_reconcile_with_exchange`; if the state row is lost or fails to load, positions are empty while the exchange still holds spot, and the bot would close a hedge that protects real spot (realizing the loss).
- Fix: a hook `_spot_confirmed_empty()` on the base class (default `True`: backtest has no other source of truth). `LiveGridStrategy` overrides it: spot base balance from the exchange (`fetch_spot_balance`) at or below the exchange dust notional; on any error it returns `False`. `_process_hedge` closes with `NO_SPOT` only when it is true; otherwise it logs a WARN and leaves the hedge (the reconcile step on the next restart or the normal exits handle it).
- Not changed: reconcile itself (it already scales positions down when the balance is smaller, never up).

**F23 – A hidden ATR failure widens the rebuilt grid.** `_rebuild_after_dropped_pending` reads ATR from the last stored bar and swallows any exception; with ATR 0 the spacing falls back to the prior spacing, or 3% of price when there is none. This is the same fallback `_init_lower_grid` already uses, but the failure was invisible.
- Fix: log a WARN with the reason (exception text, or "no ATR row") and the fallback spacing used. Behavior unchanged.

**F24 – Report counters are misleading.** `down_recenters` counts "pending" and "no hedge open" events but not hedge-dropped ones; `down_half_sells` matches `cancel open BUY`, which is logged on every `_recenter_downtrend` call, also when `carry_all` sells nothing; no counter gives the rebuild total. The PnL/cash-flow fields parse log lines with regexes, so a log-format change would silently give a false (or hidden) gap.
- Fix: rename `down_recenters` → `down_recenter_events`, `down_half_sells` → `down_recenter_calls`; add `down_partial_sells` (count of `[RECENTER_DOWN][PAPER] partial SELL` lines = real half-sell fills) and `grid_rebuilds` (all `[GRID] ... rebuild grid at` lines). Old result files keep the old keys; `compare.py`-style tools read both.
- Add a contract test that runs real strategy code paths with a recording logger (buy, grid sell, forced sell, hedge close, rebuild) and feeds the lines to `_metrics`: the regexes must find fees, TP PnL, hedge PnL and rebuilds, and `cashflow_gap` must be ≈ 0.

**F25 – Test coverage (no engine change).** Add tests (all with the fakes, each failing without the guard it pins):
- F21: failed close for SL_REVERSAL, REVERSAL_CUT, and NO_SPOT with a pending recenter (retained hedge, retained pending, grid unchanged).
- F19(b): rebuild after TP (which first runs `_rebalance_spot_after_hedge`), SL_REVERSAL, REVERSAL_CUT, NO_SPOT with a pending recenter: new grid group, no second half-sell.
- F19(a) in `carry_all` with no hedge opened: no sell, grid rebuilt once, no repeat.
- Recovery mode: MAX_LOSS / SL_REVERSAL that enter recovery_mode and then rebuild: no buy while in recovery, buys resume after `_maybe_exit_recovery_mode`.
- Spot-only: `NO_SPOT` / F19(b) paths are never reached (no hedge), F19(a) still rebuilds.
- Exposure bound (D18 below): after a rebuild with kept positions, total spot cost never exceeds the capital.

**D18 – Rebuild keeps positions but resets `grid_filled` (reviewed, no change).** `_rebuild_grid` clears `grid_filled`, so kept positions are not tied to the new levels and the new grid can buy at new levels while old positions wait for their own targets. This is the same behavior the carry modes already have in `_do_full_recenter`, and each position keeps its own target. Exposure is bounded by `available_capital` (a buy needs free cash), not by the grid. Decision: keep; pinned by the exposure test in F25. If it turns out to matter (down blocks carry up to 11 positions at the end), the candidate is an opt-in cap on carried exposure, to be designed with the drawdown circuit breaker (D17 gap 6).

**Results (2026-12-23):**
- `pytest`: 121 passed (+15 tests, 6 sub-tests). On the committed engine, 5 of the new tests fail (F22 ×2, F23 ×2, F24 ×1), as intended.
- Mutation check: removing any one F21 guard (MAX_LOSS, TP, SL_REVERSAL, REVERSAL_CUT), any one F19(b) rebuild call (NO_SPOT, MAX_LOSS, SL_REVERSAL, REVERSAL_CUT), the F19(a) rebuild, or the F22 confirmation makes a test fail. The F19(b) rebuild after `TP` was first judged dead code and removed; the equivalence rerun showed 6 of 12 runs changing, which disproved that. The path is real: path A (F3) only fulfils a pending recenter on a **later** bar, so on the bar that opened the hedge a profitable scale-in from `_process_hedge` goes to TP and drops the pending recenter. The call was restored and is now pinned by `test_f25_take_profit_on_the_opening_bar_drops_pending_and_rebuilds`. One equivalent mutant remains: the F21 guard after `NO_SPOT` (the rebuild helper already returns while the hedge is open; kept for clarity).
- Equivalence: no backtest result changed. 12 runs (`reports/equiv-check/`) are identical to the same 12 runs on the committed engine (`reports/equiv-check-head/`), which are identical to `reports/hedge-tp2-fixed/`.
- Live risk table: F22 adds one exchange call (`fetch_spot_balance`) only on the rare bar where tracked spot is empty and a hedge is open.

**Open, not fixed here:**
- **D19 – Failed hedge close has no retry cap or alert in live.** F21 retries every bar with an ERROR log. `futures_market_close_short` already sends `reduceOnly`. A retry cap plus an alert (and what to do after N failures: halt buys?) is a live-safety decision for the testnet hand-off; needs the user.
- **`hedge_naked_bars` is sampled once per bar after `on_bar`.** A close and reopen inside one bar is not seen. F18 closes the hedge before that point, so the counter staying 0 is the expected result; it is a check, not a guarantee.

### 2.8 Phase 1 verification
- `pytest` green (existing tests + one regression test per fix F1–F17 where testable with fakes).
- Re-run the local backtest; check: no ERROR lines; one `futures_orders` row per hedge leg, all closed rows `CLOSED` with PnL; equity snapshot at bar 1 equals `INITIAL_CAPITAL`; final equity = spot cash + reserve + positions + futures wallet.
- Report before/after backtest metrics (trades, realized PnL, final equity).

Results (2026-12-22):
- `pytest`: 37 passed.
- Backtest (BNBUSDT 1h, 1400 bars): 0 errors; 14 futures rows, all `CLOSED`; first snapshot equity 999.86 (1000 − 0.136 fee); engine equity 903.43 = independently computed equity 903.43. Before/after table in `CHANGELOG.md`.
- Container backtest run twice: identical trades (160 buys, 12 hedge closes); run 2 reset run 1's tables.

## 3. Phase 2 – Live readiness (Binance testnet/demo)

### 3.0 Phase 2 decisions (2026-12-22)
- **D4 – `ORDER_SIZE_USDT` is a per-order cap** on top of dynamic sizing (`0` = no cap). Recommended and applied.
- **D10 – Live orders are MARKET orders** (spot buy by quote cost, spot sell / futures by base quantity). Reason: the bot acts on closed candles; a limit order at a level the price has already crossed fills immediately as a taker anyway. Market orders give the same execution without resting orders, so no open-order tracking or cancel logic is needed. Positions are created from the confirmed fill (executed qty, average price, fees).
- **D11 – Exchange environment** `BINANCE_ENV=testnet|mainnet`, default `testnet`. `mainnet` also requires `ALLOW_MAINNET=true` (safety rule). `demo` is rejected: ccxt 4.4.90 has no Binance demo URLs; it needs a ccxt upgrade.
- **Fill contract.** Every `_io_place_spot_*` returns the order record (DB format). The base class reads `executed_qty`, `cummulative_quote_qty`, `status` and the extra `fee_quote` / `fee_base` keys. Paper modes without fill fields are treated as filled at the requested price/qty; live without a fill means no fill. `_io_open_hedge_short` returns a price or `{"price", "qty"}`; `_io_close_hedge` returns the close price, or `None` on failure (live keeps the hedge state then).
- **Accounting in live** uses the same budget tracking as paper (spot budget cash, futures budget margin, realized PnL), updated from real fills; `_io_refresh_balances` clamps the budget to the exchange free balance. `INITIAL_CAPITAL` must be > 0 in live.
- **State persistence** – one item per symbol in table `strategy_state` (positions, hedge, pending recenter, recovery flag, budgets, realized PnL), saved after every live bar and loaded at start, then reconciled against exchange balances/positions.

- **L1 Order response parsing.** `_build_spot_order_data` indexes keys (`stopPrice`, `icebergQty`, `time`, `updateTime`) that a Binance create-order response does not always include → KeyError after the order exists. Use `.get` with defaults, `transactTime` as time; never raise after an order was placed.
- **L2 Fill tracking.** Today a placed limit order is treated as filled. Track order ids; each bar poll `fetch_order` / `fetch_open_orders`; create the position only on fill; cancel stale orders on recenter (real cancel, not only DB status).
- **L3 Precision and limits.** Round qty/price with ccxt `amount_to_precision` / `price_to_precision`; skip orders below `minNotional`.
- **L4 State persistence.** Positions and hedge state live only in memory → restart loses them and re-buys filled levels. Add a `positions` table (and hedge state) and rebuild memory on start; reconcile against exchange open orders and balances.
- **L5 Live runner.** `app_runner` live mode exits after init; `connect_and_listen` calls non-existent `_process_tick`. Start the kline WebSocket loop, call `on_bar` once per closed candle, backfill indicator history on start, handle SIGTERM (ECS stop) cleanly.
- **L6 Capital rules.** `order_size_usdt` is ignored; `available_capital` becomes the whole spot free USDT, so the reserve split does not apply. Apply the reserve/futures split to exchange balances and honor `ORDER_SIZE_USDT` as a cap (**D4**: cap vs fixed size).
- **L7 API/DB call rate.** Balances are fetched and written on every bar and every hedge check. Throttle (e.g. once per bar, cache within the bar).
- **L8 Real hedge PnL.** Compute from actual fills / position info, not the order price.
- **L9 Testnet/demo switch.** `LiveGridStrategy` never passes `test_net` to `ExchangeSync`. Add `BINANCE_ENV=testnet|demo|mainnet`. ccxt has deprecated Binance futures sandbox mode in favor of demo trading ([ccxt#27039](https://github.com/ccxt/ccxt/issues/27039)); verify which mode works with the pinned ccxt version and upgrade ccxt if needed.
- **L10 Logging.** On ECS, log to stdout (CloudWatch). DynamoDB `logs` table becomes optional (`LOG_SINK=stdout|dynamodb`).

Exit: testnet/demo run ≥ 24 h, restart mid-run keeps positions, all orders reconciled.

## 4. Phase 3 – AWS ECS Fargate

### 4.1 Architecture
```
ECR (arm64 image)
   │
ECS cluster (Fargate, ARM64)
   ├─ Service "gridbot-<symbol>"  desired=1, minHealthy=0%, max=100%  (live/testnet; never 2 tasks)
   └─ Task def "gridbot-backtest" run on demand (run-task)
        │
        ├─ DynamoDB tables (IaC, on-demand, PITR on for live prefix)   via VPC gateway endpoint (free)
        ├─ Binance API / WebSocket   via public subnet + public IP, SG with no inbound rules
        ├─ Secrets: Binance keys in SSM Parameter Store SecureString or Secrets Manager (D5)
        └─ CloudWatch Logs (retention 14 days)
Backtest CSVs: S3 bucket, downloaded at task start (OHLCV_FILE=s3://...)
```

### 4.2 Decisions and defaults
- Task size: 0.25 vCPU / 0.5 GB, ARM64. Rough cost for one always-on task in `ap-southeast-1`: about $6/month compute + $3.65/month public IPv4 + DynamoDB/logs cents. **Estimate only; confirm with the AWS Pricing Calculator.**
- No NAT gateway (≈ $30+/month); public subnet with public IP and no inbound rules instead.
- Deployment config `minimumHealthyPercent=0`, `maximumPercent=100` so two bots never trade at once.
- IAM: execution role (ECR pull, logs, read the key secret); task role scoped to the table ARNs (`GetItem`, `PutItem`, `UpdateItem`, `DeleteItem`, `Query`, `Scan`, `BatchWriteItem`) and the backtest S3 prefix. No `CreateTable`; `DYNAMODB_AUTO_CREATE=false`.
- Env: `DYNAMODB_TABLE_PREFIX=live_` / `testnet_` / `backtest_`, `AWS_REGION`, no `DYNAMODB_ENDPOINT_URL`.
- Image build: `podman build --platform linux/arm64`, push to ECR. CI later.

### 4.3 Open decisions (need user input before Phase 3)
- **D5** Secret store: SSM Parameter Store SecureString (no per-secret fee) vs Secrets Manager ($0.40/secret/month, rotation).
- **D6** AWS account / CLI profile.
- **D7** Region (proposed `ap-southeast-1`; Binance blocks US IPs, so avoid `us-*`).
- **D8** IaC tool: CDK, Terraform, or CloudFormation.
- **D9** Registry: ECR in the same account (proposed).

## 5. Open decisions summary

| ID | Question | Proposed default |
|---|---|---|
| D1 | Downtrend recenter without a hedge | Clear pending, keep grid (**confirmed 2026-12-22**); **superseded 2026-12-23 by F19**: rebuild the grid at the current price (user approved fixing before backtests) |
| D2 | Backtest isolation | Reset tables of the current `backtest*` prefix at start; keep a run by giving it its own prefix, e.g. `DYNAMODB_TABLE_PREFIX=backtest_atr15_` (**confirmed 2026-12-22**) |
| D3 | Fill model (close vs high/low) | Keep close (document) |
| D4 | `ORDER_SIZE_USDT` meaning | Cap per order (**applied 2026-12-22**) |
| D10 | Live order type | MARKET orders (**applied**) |
| D11 | Exchange environment | `testnet` default; `mainnet` needs `ALLOW_MAINNET=true`; `demo` unsupported (**applied**) |
| D12 | Recenter treatment of losing spot (Option A) | `recenter_mode` added; default stays `liquidate` (see `.kiro/specs/strategy-research/design.md`) |
| D13 | Next strategy step | open – tracked in `.kiro/specs/strategy-research/design.md` §5 |
| D5 | Secret store | SSM SecureString |
| D6 | AWS account/profile | – |
| D7 | Region | `ap-southeast-1` |
| D8 | IaC tool | – |
| D9 | Registry | ECR same account |
