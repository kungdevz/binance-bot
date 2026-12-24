---
inclusion: manual
---

# Project structure

```
app_runner.py                 entry point; MODE=backtest | live (env via _strategy_options: RECENTER_MODE, OF_GATE, HEDGE_ENABLED,
                              SPACING_MODE, TP_SPACINGS; FUTURES_OHLCV_FILE, FUNDING_FILE, ...)
grid_bot/
  base_strategy.py            current engine: indicators, grid, buy/sell, recenter (recenter_mode), hedge (_hedge_price),
                              order-flow gate (of_gate), spot-only (hedge_enabled), value-area grid (spacing_mode=vp),
                              tp_spacings, downtrend rebuild (_rebuild_grid), recovery, state snapshot
  backtest_strategy.py        IGridIO for backtest (mock fills, CSV loop, warm-up, perp prices + funding)
  live_strategy.py            IGridIO for live (MARKET orders from fills, exchange balances, state + reconcile)
  live_runner.py              live loop: REST backfill, kline WebSocket (passes taker volume V), gap fill, SIGTERM
  exchange.py                 ExchangeSync: ccxt binance spot + USDT-M futures, precision, min notional, env guard
  interface/io_interface.py   IGridIO abstract methods (I/O contract)
  database/                   DynamoDB repos (grid_state, ohlcv_data, spot_orders, futures_orders,
                              account_balance, logs, strategy_state)
  strategy/order_flow.py      candle Volume Profile (VAL/POC/VAH), taker pressure, OrderFlowGate
  strategy/atr_calculator.py  TR series helper
  strategy/pyramid/           Pyramid grid package (planned, spec .kiro/specs/pyramid-grid/)
  datas/position.py           Position dataclass
  utils/util.py               ids, mock orders, Binance → DB field mapping (fees, avg fill)
  tools/preflight.py          read-only testnet checks (no orders)
  tools/status.py             run summary from DynamoDB
  tools/fetch_ohlcv.py        public spot klines (+TakerBuyVolume); --futures: perp klines + funding
  tools/backtest_report.py    run | windows | tile | sweep | summarize → reports/<name>/
                              (sweep --variants mode:gate[:spacing[:hedge on|off[:tp]]])
  tools/footprint.py          aggTrades download | per-candle footprint features (fp_*) | merge into spot CSV
  tools/pyramid_data.py       Pyramid grid data: split (hold-out / calibration) | check (avg price within bar, gaps)
  tools/results_charts.py     curves (continuous runs) | charts → reports/overview/*.png for docs/BACKTEST_RESULTS.md
  unused today: datas/strategy.py, datas/exchange.py, strategy/spacing_calculator.py (only tests/test_spacing_size.py)
tests/
  fakes.py                    in-memory repos + FakeStrategy (no DB, no network)
  test_phase1_fixes.py        Phase 1 regression tests (F1–F17)
  test_phase2_live.py         live readiness (fake exchange / ccxt client / WebSocket)
  test_option_a_futures.py    recenter modes, perp hedge price, funding
  test_order_flow.py          volume profile, pressure, gate, runner taker volume
  test_footprint.py           footprint features (stacked imbalance, absorption), fp gate state machine
  test_spot_vp_grid.py        spot-only, value-area spacing, tp_spacings, variant parse/name
  test_cashflow_fixes.py      F18–F25: naked hedge, downtrend rebuild, failed close, report fields, exit-path coverage
  (+ legacy test_db, test_grid_init, test_hedge_recenter, test_on_candle, test_spacing_size, test_exchange)
Containerfile, compose.yaml   image + local stack (DynamoDB Local, bot backtest, bot-live testnet)
.env.example                  key/strategy template (copy to .env, never commit)
data/                         downloaded CSVs, aggtrades/ zips, *_fp.csv, tiles (gitignored)
reports/                      backtest results; README.md = findings per study; overview/ = charts
docs/BACKTEST_RESULTS.md      all backtest results with charts
docs/TESTNET_RUNBOOK.md       hand-off: ≥ 24 h testnet run on another machine
docs/CEX_Crypto_Weekly_Grid_Complete_Manual_EN.md   source manual for the Pyramid grid (TH copy: ..._TH.md)
CHANGELOG.md                  change log (what, why, files, verification) per step
.kiro/agents/                 custom agents: grid-engineer (code: Pyramid R2–R10, engine fixes), grid-researcher (studies: Pyramid R11–R12,
                              current-engine studies), grid-reviewer (read-only review of code, specs, reports)
.kiro/skills/                 project skills: pyramid-grid (Pyramid grid build + study); current engine: grid-backtest-study,
                              grid-engine-fix, cashflow-audit; both: trading-research-principles
.agents/skills/, skills-lock.json   installed skills (backtesting-frameworks, python-testing-patterns; skills.sh, pinned commit)
.kiro/specs/stabilize-and-deploy/   phases 0–3: DynamoDB/podman, fixes F1–F25, live readiness, AWS
.kiro/specs/strategy-research/      current-engine studies R1–R10 (fees, futures, recenter modes, blocks, order flow,
                                    footprint, spot-only / vp spacing, tp2, hold-out)
.kiro/specs/pyramid-grid/           Pyramid grid: README.md index + r01-spec-scope … r12-holdout-docs/
                                    (each requirements.md, design.md, tasks.md)
```

## Per-bar flow of the current engine (`BaseGridStrategy.on_bar` → `_on_bar`, then `_persist_state`)
1. `_calc_atr_ema` → upsert `ohlcv_data`; order-flow gate update + reading (if `of_gate != off` or `spacing_mode=vp`); `_fp_update` with `bar_features` (fp modes)
2. read latest indicator row, `_maybe_exit_recovery_mode`
3. load active grid from DB if memory is empty (levels held by open positions stay filled)
4. init grid, or `_recalc_spacing_if_needed` + `_maybe_recenter_grid` (path depends on `recenter_mode`)
5. `_of_exit` on breakdown (`of_gate=exit`: candle breakdown; `fp_exit`: stacked sell imbalances)
6. `_process_buy_grid` (buy gate first), `_process_sell_grid`
7. `_process_hedge` (skipped when `hedge_enabled=false`; closes a hedge with no spot, `NO_SPOT`) → `_ensure_hedge_ratio` / `_manage_hedge_exit` (prices via `_hedge_price`)

Backtest only: `BacktestGridStrategy.on_bar` sets `_bar_ts` and settles funding before step 1.
