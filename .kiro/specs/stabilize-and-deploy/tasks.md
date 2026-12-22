# Tasks: Stabilize and deploy

Requirements: #[[file:.kiro/specs/stabilize-and-deploy/requirements.md]] · Design: #[[file:.kiro/specs/stabilize-and-deploy/design.md]] · Change log: #[[file:CHANGELOG.md]]

Rule: every completed task gets a `CHANGELOG.md` entry (what, why, files, verification).

## Phase 0 – DynamoDB + local stack (done)
- [x] Replace MySQL with DynamoDB repos (`grid_bot/database/*`), verify every method against DynamoDB Local — Req 1
- [x] `Containerfile` (arm64, non-root, optional CA build secret), `compose.yaml`, `.containerignore` — Req 2
- [x] Clean `requirements.txt`, add `requirements-dev.txt`
- [x] Local backtest end to end in podman (1400 bars, exit 0) — Req 2
- [x] Steering (`product.md`, `tech.md`, `structure.md`), requirements, design, tasks, change log

## Phase 1 – Fix engine / backtest correctness (done, accepted 2026-12-22)
- [x] 1. Test harness (F0) — Req 3
  - [x] 1.1 `FakeStrategy`: `_io_refresh_balances`, `util`, missing attributes matching `BaseGridStrategy` defaults
  - [x] 1.2 `FakeAccountBalance.insert_balance_with_type` accepts `side`
  - [x] 1.3 Point `test_spacing_size.py` at `SpacingCalculator`; fix the `_refresh_balances_from_db` test
  - [x] 1.4 Add `tests/__init__.py`; stale tests fixed (4 asserted outdated behavior)
- [x] 2. Indicators — Req 4
  - [x] 2.1 F1 rolling history window in `BacktestGridStrategy._run` + test
  - [x] 2.2 F2 sort DB history ascending, dedupe current bar in `_calc_atr_ema` + test
- [x] 3. Recenter — Req 5
  - [x] 3.1 F4 skip `_maybe_recenter_grid` while `pending_recenter` is set + test
  - [x] 3.2 F3 fulfil pending only on a later bar with `hedge_pnl > 0` + test
  - [x] 3.3 D1 no hedge → keep grid, no pending (confirmed) + test
- [x] 4. Hedge persistence and accounting — Req 6
  - [x] 4.1 F5 single write per hedge open (`_io_*` no DB writes) + test
  - [x] 4.2 F6 close all hedge rows with real PnL before clearing state + test
  - [x] 4.3 F7 hedge PnL to futures wallet only + test
  - [x] 4.4 F8 equity includes futures wallet + test
  - [x] 4.5 F9 shared `_paper_settle_sell` for every sell path + test
  - [x] 4.6 F10 mock hedge sides SELL/BUY, open error returns None + test
- [x] 5. Backtest isolation — Req 7
  - [x] 5.1 F11 backtest `_io_refresh_balances` no-op + test
  - [x] 5.2 F12 reset `backtest*` tables at run start (D2 confirmed; keep a run via its own prefix) + test
- [x] 6. Small fixes — Req 8
  - [x] 6.1 F13 backtest sell record uses sell price / bar time + test
  - [x] 6.2 F14 live `record_hedge_balance` passes `side` + test
  - [x] 6.3 F15 honor `logger` argument
  - [x] 6.4 F16 bar time (UTC) for grid rows and snapshots + test
  - [x] 6.5 F17 backtest reads strategy env vars in `app_runner.py`
- [x] 7. Verify Phase 1
  - [x] 7.1 All unit tests green (37 passed)
  - [x] 7.2 Re-run local backtest; DB rows and equity invariants hold; container run twice gives identical trades
  - [x] 7.3 User reviewed metrics and confirmed D1, D2
  - [x] 7.4 Commit Phase 0 + Phase 1 on branch `feat/dynamodb-phase1-fixes`, pushed to GitHub (PR not opened, not merged)

## Phase 2 – Live readiness (code complete 2026-12-22) — Req 9
- [x] D4 `ORDER_SIZE_USDT` = per-order cap; D10 MARKET orders; D11 env guard (design §3.0)
- [x] L1 Order response parsing without KeyError + tests
- [x] L2 Positions only from confirmed fills; failed/partial sells keep the position (MARKET orders → no resting orders to cancel) + tests
- [x] L3 Precision / minNotional / futures symbol resolution + tests (rules checked on public testnet)
- [x] L4 Persist positions + hedge state (`strategy_state`), reconcile on start + tests
- [x] L5 WebSocket runner, history backfill, gap fill, SIGTERM handling + tests (WebSocket checked on public testnet)
- [x] L6 Budget clamped to exchange balances, `ORDER_SIZE_USDT` cap + tests
- [x] L7 Throttle balance calls + test
- [x] L8 Hedge from real fills; close failure keeps the hedge + test
- [x] L9 `BINANCE_ENV=testnet|mainnet` + `ALLOW_MAINNET`; ccxt 4.4.90 has no demo URLs → demo rejected + test
- [x] L10 `LOG_SINK=stdout|dynamodb` + test
- [x] L11 Emergency cut keeps the position when the sell fails + test
- [x] Backtest results unchanged after the refactor (equity 903.4306, realized −90.3662)
- [x] Hand-off package for another machine (this Mac must not reach the testnet): `docs/TESTNET_RUNBOOK.md`, `bot-live` compose service, `.env.example`, `grid_bot/tools/preflight.py`, `grid_bot/tools/status.py`
- [ ] **Authenticated testnet run ≥ 24 h with a restart** — handed off; follow `docs/TESTNET_RUNBOOK.md`, send back `testnet-status.txt`, `testnet-run.log` and the §0 table
- [ ] Review the testnet results; fix findings (e.g. futures testnet keys unavailable → ccxt upgrade for demo trading)
- [ ] User accepts Phase 2

## Strategy study (2026-12-22, `reports/README.md`)
- [x] Paper sell fee = `spot_fee_rate` + test
- [x] Backtest tools: `fetch_ohlcv` (spot + `--futures`), `backtest_report run|windows|sweep`
- [x] Regime windows (up/down/sideways × BNB/BTC/ETH) and 144-run parameter sweep
- [x] Futures data in backtests (perp-priced hedge + funding) + tests; impact −0.02 pp on average
- [x] Option A `recenter_mode=liquidate|carry|carry_all` + tests; 108-run comparison
- [x] Re-test on 72 non-overlapping 30-day blocks with fixed labels (`reports/tiles-30d-perp/`)
- [x] Order-flow step 1: candle Volume Profile + taker pressure gate `of_gate=off|buy|exit` + tests; 414-run comparison (`reports/order-flow-gate/`)
- [ ] **Decide the next strategy step**: tick-level footprint (order-flow step 2), Option B (protective hedge), adopt `liquidate + gate:buy` / `carry_all` as default, or stop tuning (defaults stay `liquidate`, gate `off`)

## Phase 3 – AWS ECS Fargate (needs D5–D9) — Req 10
- [ ] IaC: ECR, DynamoDB tables (+PITR for live), S3 for CSVs, IAM roles, log group, VPC/subnets/SG + DynamoDB gateway endpoint
- [ ] ECS cluster, backtest task definition, live service (desired 1, min 0% / max 100%)
- [ ] Build + push arm64 image to ECR
- [ ] Run backtest task on Fargate and compare with local results
- [ ] Testnet service on Fargate
- [ ] Mainnet only after explicit user approval
