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
- Backtest CSVs live in `./data/` (gitignored). Columns: `Time,Open,High,Low,Close,Volume`.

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
- Comments in the existing code are partly Thai; keep them. New code and docs in English.
