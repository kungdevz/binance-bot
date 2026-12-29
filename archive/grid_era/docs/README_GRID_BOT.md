# Grid Bot – ATR-Based Lower-Only Grid + Futures Hedge (USDT-Only)

## 1. Overview

This bot is designed as a **USDT-only spot grid trading system** enhanced with a **short-futures hedge** and **ATR-based dynamic spacing**:

- Capital is **100% USDT** — no long-term coin holding; spot positions exist only when opened by grid orders.  
- Uses **lower-only grid**: places BUY orders as price declines through predefined levels.  
- Grid spacing adapts dynamically based on **ATR(14/28)** to match market volatility.  
- When price breaks below the lowest grid → automatically opens **futures short hedge** to offset spot drawdown.  
- Hedge profit is used to **rebalance and reduce spot losses**.  
- Supports **Backtest / Forward Test** using simulation, and **Live Trading** via Binance Spot/Futures (ccxt).

---

**Backtest results with charts:** [docs/BACKTEST_RESULTS.md](docs/BACKTEST_RESULTS.md).

**Next design (proposal only, not built or tested):** [docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md](docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md), the Regime-Adaptive Concentrated LIFO & House-Money Alpha System v3.0.

## Project Archive Status (Closed — Research Complete v1.0 to v3.0)
Grid Trading research line: **closed, NO-GO, archived for reference** (tags `v3.0-research-complete`, `v3.0-grid-research-closed`). No strategy line passed its hard gates on clean data. The trend-following line (`trend_v1`, tag `v1.0-trend-study-complete`) is also closed as NO-GO.

| Line | Result | Where |
|---|---|---|
| Current engine v1 / v1 no-hedge | no variant profitable on average | [docs/BACKTEST_RESULTS.md](docs/BACKTEST_RESULTS.md) |
| Pyramid VWAP-ATR-ADX grid | NO-GO (§11) | `reports/pyramid-*`, `.kiro/specs/pyramid-grid/` |
| Cash-flow Harvester v2.0 / v2.1 | NO-GO (§12) | `reports/harvester-*`, `.kiro/specs/cashflow-harvester/` |
| Barbell portfolio B1 / B2 | NO-GO (§13) | `reports/barbell-portfolio-v1`, `.kiro/specs/` |
| Regime-Adaptive LIFO & House-Money Alpha v3.0 | NO-GO on one-shot hold-outs (§14) | [manual](docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md), `reports/regime-v3-holdouts/`, `.kiro/specs/regime-cashflow-v3/` |
| Pure Trend-Following `trend_v1` (long-only spot, Donchian 20d / 10d + Chandelier 3 ATR, Binance TH, `r_earn` 0.0) | NO-GO on one-shot study (§15): positive expectancy (PF 1.83–4.55, MDD 6.6–7.5% on the decisive portfolios) but CAGR 13.3% / 4.2% vs the 15% gate, because 1% risk at a 3-ATR stop under-allocates capital | `grid_bot/strategy/trend_v1/`, `reports/trend-v1-study/`, `.kiro/specs/trend-following-v1/`, [spec](docs/TREND_FOLLOWING_V1_SPEC.md) |

Two old branches are kept as tags, not merged: `archive/cashflow-harvester` (one documentation commit) and `archive/refactor-base-strategy-modes` (an unmerged refactor of the current engine).

## 2. Architecture

### 2.1 Strategy Layer

#### `BaseGridStrategy`
Core engine containing:

- Indicator engine: TR, ATR14, ATR28, EMA14/28/50/100/200  
- Grid management: initialize, recalc spacing, recenter grid  
- Spot trading workflow: BUY/SELL with profit target = entry + spacing  
- Hedge system: open/scale/close short positions, rebalance spot holdings  
- Writes OHLCV data and snapshots to DB (backtest).

#### `BacktestGridStrategy`
- Simulates spot and futures trades.  
- Writes simulated orders to DB.  
- Reads a CSV file: `Time,Open,High,Low,Close,Volume`.

#### `LiveGridStrategy`
- Executes real MARKET orders via `ExchangeSync`; positions come from confirmed fills (avg price, fees).  
- Syncs spot/futures balances into DB; the bot budget is clamped to exchange free balances.  
- Persists state (`strategy_state`) and reconciles it with the exchange on start.

---

### 2.2 I/O Layer — `IGridIO`

Defines abstract methods:

- `_io_place_spot_buy(...)`  
- `_io_place_spot_sell(...)`  
- `_io_open_hedge_short(...)`  
- `_io_close_hedge(...)`  
- `_run(...)`

Concrete classes implement them for backtest or live.

---

### 2.3 Exchange Layer — `ExchangeSync`

- Spot: market buy by cost, market sell by quantity (rounded to step size, min-notional checked)  
- Futures: market short / reduce-only close on the USDT-M perpetual  
- Fetch spot/futures balances  
- `BINANCE_ENV=testnet|mainnet` (mainnet needs `ALLOW_MAINNET=true`)

---

### 2.4 Database Layer (DynamoDB)

All repos inherit from `BaseDynamoRepo` (boto3). Table names are `<DYNAMODB_TABLE_PREFIX><table>`; all tables use on-demand billing.

| Repository | Table | Keys | Purpose |
|-----------|--------|------|---------|
| `GridState` | `grid_state` | PK `symbol`, SK `grid_key` (`<group_id>#<price>`) | Active grid levels and spacing |
| `OhlcvData` | `ohlcv_data` | PK `symbol`, SK `timestamp` | OHLCV + indicator storage |
| `SpotOrders` | `spot_orders` | PK `order_id`; GSIs `grid_id-binance_time-index`, `symbol-binance_time-index` | Spot trade history |
| `FuturesOrders` | `futures_orders` | PK `order_id` (N); GSI `symbol-time-index` | Hedge orders & PnL |
| `AccountBalance` | `account_balance` | PK `account_key` (`<TYPE>#<symbol>`), SK `record_id` | Equity snapshots |
| `Logger` | `logs` | PK `log_date`, SK `log_id` | Application logging (non-development only) |

Missing tables are created automatically when `DYNAMODB_AUTO_CREATE=true` (default). Set it to `false` when tables are managed by IaC.

---

## 3. Core Strategy Workflow

### Step 1 — Update Indicators  
- Compute ATR/EMA  
- Insert OHLCV row

### Step 2 — Load Grid  
- Load active grid from DB if not loaded

### Step 3 — Initialize / Adjust / Recenter  
- Initialize grid on first run  
- Adjust spacing dynamically  
- Recenter grid when price drifts or grid nearly consumed

### Step 4 — BUY Logic  
BUY spot when price hits lower grid:

- Record position  
- Set sell target = entry + spacing  
- Deduct capital  
- Snapshot balance (backtest)

### Step 5 — SELL Logic  
SELL spot when price ≥ target:

- Realize profit  
- Add capital  
- Persist order record

### Step 6 — Hedge Logic  
Triggered when price breaks lowest grid:

- Open/scale hedge short  
- Close hedge on PnL or EMA/ATR reversal  
- Use hedge profit to reduce spot bag

---

## 4. Modes & Runner

### `app_runner.py`
Selects mode via environment:

| MODE | Description |
|------|-------------|
| `backtest` | Run simulation with OHLCV CSV |
| other | Live trading mode |

Live mode runs `grid_bot/live_runner.py`: REST backfill + kline WebSocket, one `on_bar` per closed candle.

---

## 5. Environment Variables

### DB (DynamoDB)
```
AWS_REGION              # default ap-southeast-1
DYNAMODB_ENDPOINT_URL   # e.g. http://localhost:8000 for DynamoDB Local; unset on AWS
DYNAMODB_TABLE_PREFIX   # default gridbot_; use different prefixes to isolate backtest/live
DYNAMODB_AUTO_CREATE    # true (default) | false
```

### Binance Keys
Spot:
```
API_SPOT_KEY
API_SPOT_SECRET
API_SPOT_KEY_TEST
API_SPOT_SECRET_TEST
```

Futures:
```
API_FUTURE_KEY
API_FUTURE_SECRET
API_TEST_KEY_FUTURE
API_TEST_SECRET_FUTURE
```

### Strategy
```
INITIAL_CAPITAL        # trading budget in USDT; must be > 0 in live mode
GRID_LEVELS
ATR_MULTIPLIER
ORDER_SIZE_USDT        # per-order cap on top of dynamic sizing (0 = no cap)
RESERVE_RATIO          # reserve and futures-margin share, each = INITIAL_CAPITAL * ratio
SYMBOL                 # e.g. BNB/USDT
FUTURES_SYMBOL         # e.g. BNB/USDT (resolved to the USDT-M perpetual BNB/USDT:USDT)
OHLCV_FILE             # backtest CSV
BACKTEST_HISTORY_BARS  # rolling indicator window per bar (default 250)
BACKTEST_RESET         # true (default): clear this run's backtest* tables at start
RECENTER_MODE          # liquidate (default) | carry | carry_all  (see reports/README.md)
FUTURES_OHLCV_FILE     # backtest: perp candles for hedge prices (optional)
FUNDING_FILE           # backtest: funding rates, settled every 8h while a hedge is open (optional)
```

### Backtest study tools
```bash
python -m grid_bot.tools.fetch_ohlcv BNBUSDT --days 730            # spot candles (public)
python -m grid_bot.tools.fetch_ohlcv BNBUSDT --days 730 --futures  # perp candles + funding (public archive)
python -m grid_bot.tools.backtest_report windows data/BNBUSDT_1h_730d.csv
python -m grid_bot.tools.backtest_report sweep data/windows/*.csv --name my-sweep --modes liquidate carry --futures on
```
Needs DynamoDB Local (`podman-compose up -d dynamodb`) and `DYNAMODB_ENDPOINT_URL=http://127.0.0.1:8000`. Results: `reports/<name>/`.

### Live trading
```
BINANCE_ENV     # testnet (default) | mainnet
ALLOW_MAINNET   # must be true to use mainnet (real money)
TIMEFRAME       # kline interval, default 1h
BINANCE_WS_URL  # optional WebSocket base override
```
Live mode uses MARKET orders, builds positions from confirmed fills, saves its state
(positions, hedge, budgets) in the `strategy_state` table after every bar, and reconciles with
exchange balances/positions on start. Fund the spot wallet with the spot budget + reserve and the
futures wallet with the futures margin share; the bot never uses more than its budget even if the
wallets hold more.

### Logging
```
ENVIRONMENT = development | production
LOG_SINK    = stdout | dynamodb   # default: stdout in development, dynamodb otherwise; use stdout on ECS
```

---

## 6. How to Run

### Install
```bash
pip install -r requirements.txt        # runtime
pip install -r requirements-dev.txt    # + pytest, notebook deps
```

### Local stack (podman)
DynamoDB Local + the bot image. Put the OHLCV CSV in `./data/` (gitignored).
```bash
podman build --platform linux/arm64 -t localhost/binance-grid-bot:local -f Containerfile .
# behind a TLS-intercepting proxy, add: --secret id=ca,src=/path/to/ca-bundle.crt
podman-compose up -d dynamodb
OHLCV_CSV=BNBUSDT_1h.csv podman-compose run --rm bot   # backtest, tables prefixed backtest_
podman-compose down                                    # data persists in volume dynamodb-data
```

### Backtest Example
```bash
export MODE=backtest
export SYMBOL="BNB/USDT"
export FUTURES_SYMBOL="BNB/USDT"
export OHLCV_FILE="/mnt/data/ohlcv.csv"
python app_runner.py
```

### Live Example (Binance testnet)
```bash
export MODE=live
export BINANCE_ENV=testnet
export SYMBOL="BNB/USDT"
export FUTURES_SYMBOL="BNB/USDT"
export INITIAL_CAPITAL=1000
export DYNAMODB_TABLE_PREFIX=testnet_
# testnet keys: API_SPOT_KEY_TEST / API_SPOT_SECRET_TEST, API_TEST_KEY_FUTURE / API_TEST_SECRET_FUTURE
python app_runner.py
```
The runner backfills indicator history, then trades on each closed candle from the kline WebSocket.
SIGTERM / Ctrl-C finishes the current bar, saves state and exits.

In containers: `cp .env.example .env`, fill in the testnet keys, then
`podman-compose run --rm bot-live python -m grid_bot.tools.preflight` and `podman-compose up -d dynamodb bot-live`.
Full procedure: [docs/TESTNET_RUNBOOK.md](docs/TESTNET_RUNBOOK.md).

### Agent tooling (Kiro)
Only needed if you use the Kiro agents in `.kiro/agents/` (`grid-engineer`, `grid-researcher`, `grid-reviewer`). The bot itself needs no MCP server.

What ships with the repo (nothing to install):
- Project skills: `.kiro/skills/` (`grid-backtest-study`, `grid-engine-fix`, `cashflow-audit`, `trading-research-principles`).
- Installed skills: `.agents/skills/` (`backtesting-frameworks`, `python-testing-patterns`), pinned in `skills-lock.json`. Refresh with `npx skills update -p -y`.

One-time setup per machine: the git MCP server. Each agent starts it with `uvx --offline mcp-server-git --repository .` (defined in the agent file), so it must be in the uv cache first:
```bash
# needs uv/uvx; behind a TLS-intercepting proxy use a bundle of certifi + your corporate CA
# (the corporate CA alone fails), e.g.:
#   cat "$(uv run --no-project --with certifi python -m certifi)" /path/to/corporate-ca.crt > /tmp/combined-ca.pem
SSL_CERT_FILE=/tmp/combined-ca.pem uvx mcp-server-git --help    # downloads into the uv cache
uvx --offline mcp-server-git --help                              # check: starts without network
```
If this step is skipped, the agents still work with their built-in file and shell tools; only the `@git/*` tools are missing.

Optional, from your user-level `~/.kiro/settings/mcp.json` (the agents use them if present, else ignore them):
- `fetch` (`uvx mcp-server-fetch`): duplicates the built-in web tools.
- `awslabs.aws-documentation-mcp-server`: AWS docs lookup, useful for Phase 3 (ECS Fargate).

Do **not** install trading MCP servers (CCXT MCP, Perp CLI, broker MCPs): they can place orders. The agents only use public market data.

---

## 7. File Structure

| File | Purpose |
|------|---------|
| `base_strategy.py` | Core grid & hedge engine |
| `backtest_strategy.py` | Backtest runner |
| `live_strategy.py` | Live trading |
| `exchange.py` | ccxt wrapper (MARKET orders, precision, min notional, env guard) |
| `live_runner.py` | WebSocket candle loop, REST backfill, SIGTERM handling |
| `strategy_state.py` | Live state persistence |
| `io_interface.py` | Abstract I/O |
| `app_runner.py` | Entry point (backtest / live) |
| `grid_states.py` | Grid DB repo |
| `ohlcv_data.py` | OHLCV DB repo |
| `spot_orders.py` | Spot DB repo |
| `future_orders.py` | Futures/hedge DB repo |
| `account_balance.py` | Balance snapshots |
| `logger.py` | Logging to DB |
| `base_database.py` | DynamoDB base repo (boto3) |
| `Containerfile`, `compose.yaml` | Image + local stack |
