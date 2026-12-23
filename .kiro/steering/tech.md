# Tech stack and commands

## Stack
- Python 3.12, pandas, numpy, ccxt 4.4.x, boto3, websockets, python-dotenv.
- Database: Amazon DynamoDB (DynamoDB Local in podman for local runs). MySQL was removed.
- Containers: podman + podman-compose (no docker on this Mac). Host is Apple Silicon (arm64).
- Target runtime: AWS ECS Fargate, arm64 (Graviton). Planned region `ap-southeast-1` (pending user confirmation).

## Commands
```bash
# unit tests (no install into the repo; temporary env)
uv run --no-project --python 3.12 --with-requirements requirements.txt --with pytest python -m pytest -q -p no:cacheprovider tests
# if the corporate proxy blocks PyPI (invalid peer certificate), add --offline to use the uv cache

# build image (arm64; CA secret only needed behind the corporate TLS proxy)
podman build --platform linux/arm64 \
  --secret id=ca,src=$HOME/.oh-my-zsh/custom/plugins/zsh-proxy/certs/krungsri-ca-bundle.crt \
  -t localhost/binance-grid-bot:local -f Containerfile .

# local stack
podman-compose up -d dynamodb
OHLCV_CSV=BNBUSDT_1h.csv podman-compose run --rm bot   # backtest, tables prefixed backtest_
podman-compose down
```
- DynamoDB Local listens on `127.0.0.1:8000`. Host-side scripts use `DYNAMODB_ENDPOINT_URL=http://127.0.0.1:8000` with dummy AWS keys.
- Backtest CSVs live in `./data/` (not committed). Columns: `Time,Open,High,Low,Close,Volume[,TakerBuyVolume]`; perp files `Time,Open,High,Low,Close,Volume`; funding files `Time,Rate,Estimated`.

## Backtest research commands
```bash
export DYNAMODB_ENDPOINT_URL=http://127.0.0.1:8000 AWS_ACCESS_KEY_ID=local AWS_SECRET_ACCESS_KEY=local AWS_REGION=ap-southeast-1 PYTHONPATH=$PWD
export EXTRA_CA_BUNDLE=$HOME/.oh-my-zsh/custom/plugins/zsh-proxy/certs/krungsri-ca-bundle.crt   # downloads behind the corporate proxy
UV="uv run --offline --no-project --python 3.12 --with-requirements requirements.txt"

$UV python -m grid_bot.tools.fetch_ohlcv BNBUSDT --days 730              # spot klines (+TakerBuyVolume)
$UV python -m grid_bot.tools.fetch_ohlcv BNBUSDT --days 730 --futures    # perp klines + funding
$UV python -m grid_bot.tools.backtest_report tile data/*_1h_730d.csv --bars 720 --warmup 720 --out data/tiles_of
$UV python -m grid_bot.tools.backtest_report sweep data/tiles_of/*_t*.csv --name <name> \
    --modes liquidate carry_all --gates off buy --futures on --warmup 720 --workers 4
$UV python -m grid_bot.tools.backtest_report summarize --results reports/<name>/results.json --tiles data/tiles_of/tiles.json

# tick footprint (aggTrades, large: BNB 2 years ≈ 4.3 GB, BTC ≈ 20 GB) → fp_* columns → footprint gate
$UV python -m grid_bot.tools.footprint download BNBUSDT --start 2024-12 --end 2026-12   # resumable, retries 5xx
$UV python -m grid_bot.tools.footprint build BNBUSDT                                    # ~7 s per month
$UV python -m grid_bot.tools.footprint merge data/BNBUSDT_1h_730d.csv data/BNBUSDT_FOOTPRINT_1h.csv
$UV python -m grid_bot.tools.backtest_report tile data/BNBUSDT_1h_730d_fp.csv --bars 720 --warmup 720 --out data/tiles_fp
$UV python -m grid_bot.tools.backtest_report sweep data/tiles_fp/BNBUSDT_t*.csv --name <name> \
    --modes liquidate carry_all --gates off fp_buy --futures on --warmup 720
```
```bash
# spot-only / value-area spacing / take-profit variants (mode:gate[:spacing[:hedge on|off[:tp]]])
$UV python -m grid_bot.tools.backtest_report sweep data/tiles_of/*_t*.csv --name <name> --futures on --warmup 720 \
    --variants liquidate:off carry_all:off:atr:off:2 carry_all:buy:vp:off:2
```
- Every result set must reconcile: `cashflow_gap` ≈ 0 and `hedge_naked_bars == 0` per run (skill `cashflow-audit`).
- Agents: `grid-engineer`, `grid-researcher`, `grid-reviewer` (`.kiro/agents/`); they load the project skills and a git MCP server (`uvx --offline mcp-server-git`, from the uv cache). To install new PyPI/npm tools behind the proxy, use a CA bundle of certifi + the Krungsri CA in `/tmp` (`SSL_CERT_FILE` for uv, `NODE_EXTRA_CA_CERTS` for npx); the Krungsri bundle alone fails.
- Long sweeps: start them with the background process tool and poll the log; one run takes ~7–18 s.
- Data sources: public market data only (`data-api.binance.vision`, `data.binance.vision` archive). Never call account/order endpoints from this Mac.
- Methodology rules: evaluate on non-overlapping blocks with labels fixed before the run (down ≤ −10%, up ≥ +10%, sideways ±3%, else drift); never pick extreme windows; fix thresholds up front (no fitting to test data); report paired differences on the same block and distinct dates per label; copy `tiles.json` into the report folder.
- Each result set goes to `reports/<name>/` (results.json, results.md, summary.md, tiles.json) and is summarized in `reports/README.md` + `CHANGELOG.md`.
- **Placebo rule:** a filter that keeps the bot out of the market must be compared with the same signals shifted in time (e.g. `np.roll` by 7/14/21 days on the `fp_*` columns). Report "real minus placebo" per block; a gain the placebo also gets is "trading less", not signal value.
- Check derived data against a source of truth before using it (e.g. footprint volume and taker-buy volume must equal the klines).

## DynamoDB conventions
- All repos extend `BaseDynamoRepo` (`grid_bot/database/base_database.py`). Keep public method names and return shapes stable; strategy code depends on them.
- Table name = `DYNAMODB_TABLE_PREFIX` + suffix. Use separate prefixes for backtest (`backtest_`) and live (`gridbot_` or `live_`).
- Floats go in as `Decimal` via `clean_item`/`to_dynamo`; NaN/inf are dropped. Values come back via `from_dynamo`; repos cast known float columns explicitly (DynamoDB returns `100.0` as `100`).
- On-demand billing. `DYNAMODB_AUTO_CREATE=true` locally; `false` on AWS (tables come from IaC, task role has no CreateTable).
- Use `ConsistentRead` on base-table reads that must see the previous write (balances). GSIs are eventually consistent; don't read-your-write through a GSI.

## Network / proxy on this Mac
- Corporate TLS interception: Python HTTPS calls need `REQUESTS_CA_BUNDLE=~/.oh-my-zsh/custom/plugins/zsh-proxy/certs/krungsri-ca-bundle.crt`; image builds pass it as a build secret.
- Never copy the CA bundle into the repo or into an image layer.
- Do not stop/restart the podman machine from an agent shell (the sandbox cannot relaunch the VM). Ask the user to run `podman machine start`.
- Run `podman build` as a background process (it can exceed a tool timeout). macOS has no `timeout` command.

## Coding conventions
- Keep the I/O split: strategy logic in `BaseGridStrategy`; exchange/mock side effects only in `_io_*` methods of `BacktestGridStrategy` / `LiveGridStrategy`.
- Budget accounting (`available_capital`, `realized_grid_profit`, `futures_available_margin`) is tracked in the base class in all modes from fills. Live clamps it to exchange free balances at use time (`_spendable_spot` / `_spendable_futures`); never overwrite the budget with a balance refresh.
- I/O contract: `_io_place_spot_*` return the order record with `executed_qty` etc. (`{}` = no fill); `_io_open_hedge_short` returns a price or `{"price","qty"}`; `_io_close_hedge` returns the close price or `None` (failure → keep hedge). All spot sells go through `_execute_spot_sell`.
- Live orders are MARKET orders. Default `BINANCE_ENV=testnet`; never set `ALLOW_MAINNET=true` without explicit user approval.
- Python HTTPS to Binance on this Mac: append the Krungsri CA to the certifi bundle (the Krungsri bundle alone fails verification).
- Each bug fix gets a regression test in `tests/` using the fakes in `tests/fakes.py` (no DB, no network).
- New strategy options are opt-in with the old behavior as default (`recenter_mode`, `of_gate`, `hedge_enabled`, `spacing_mode`, `tp_spacings`); read env in `app_runner._strategy_options()`; add the attribute to `FakeStrategy` and accept extra `on_bar` keywords (`taker_buy_volume`) in test stubs.
- Hedge prices go through `_hedge_price()`; never compute hedge PnL from the spot price directly.
- `grid_bot/base_strategy.py` may fail to save through the editor right after a script edited it; apply larger edits with a Python patch script that asserts each replacement matches once, then run the tests.
- Comments in the existing code are partly Thai; keep them. New code and docs in English.
