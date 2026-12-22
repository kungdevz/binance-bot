# Project structure

```
app_runner.py                 entry point; MODE=backtest | live
grid_bot/
  base_strategy.py            engine: indicators, grid, buy/sell, recenter, hedge, recovery
  backtest_strategy.py        IGridIO for backtest (mock fills, CSV loop)
  live_strategy.py            IGridIO for live (ccxt orders, exchange balances)
  exchange.py                 ExchangeSync: ccxt binance spot + futures clients
  interface/io_interface.py   IGridIO abstract methods
  database/                   DynamoDB repos (grid_state, ohlcv_data, spot_orders,
                              futures_orders, account_balance, logs, strategy_state)
  datas/position.py           Position dataclass (used)
  datas/strategy.py, datas/exchange.py, strategy/spacing_calculator.py   unused today
  strategy/atr_calculator.py  TR series helper
  utils/util.py               ids, mock orders, Binance -> DB field mapping
tests/                        unittest/pytest with fakes (tests/fakes.py)
Containerfile, compose.yaml   image + local stack (DynamoDB Local)
data/                         backtest CSVs (gitignored)
CHANGELOG.md                  change log (what, why, files, verification) per phase
.kiro/specs/stabilize-and-deploy/   requirements.md + design.md + tasks.md (current plan)
tests/test_phase1_fixes.py    regression tests for Phase 1 fixes (F1–F16)
tests/test_phase2_live.py     live-readiness tests (fake exchange / ccxt client / WebSocket)
grid_bot/live_runner.py       live loop: REST backfill, kline WebSocket, gap fill, SIGTERM
grid_bot/database/strategy_state.py   live state snapshot per symbol
grid_bot/tools/preflight.py   read-only testnet checks (no orders)
grid_bot/tools/status.py      run summary from DynamoDB
grid_bot/tools/fetch_ohlcv.py public spot candles; --futures: perp candles + funding (data.binance.vision)
grid_bot/tools/backtest_report.py  run / windows / sweep backtests → reports/<name>/
reports/                      backtest study results (README.md = findings)
docs/TESTNET_RUNBOOK.md       hand-off: ≥ 24 h testnet run on another machine
.env.example                  key/strategy template (copy to gitignored .env)
```

## Per-bar flow (`BaseGridStrategy.on_bar`)
1. `_calc_atr_ema` → upsert `ohlcv_data`
2. read latest indicator row, `_maybe_exit_recovery_mode`
3. load active grid from DB if memory is empty
4. init grid, or `_recalc_spacing_if_needed` + `_maybe_recenter_grid`
5. `_process_buy_grid`, `_process_sell_grid`
6. `_process_hedge` → `_ensure_hedge_ratio` / `_manage_hedge_exit`
