# Requirements: Stabilize the grid bot and deploy to AWS ECS Fargate

Related: #[[file:.kiro/specs/stabilize-and-deploy/design.md]] · #[[file:.kiro/specs/stabilize-and-deploy/tasks.md]] · change log #[[file:CHANGELOG.md]]

## Introduction
The grid bot (USDT-only lower grid + short futures hedge, ATR spacing) must be made correct and testable, run locally in podman, and then run on AWS ECS Fargate. Work is split into phases; each phase has to be accepted by the user before the next one starts.

| Phase | Scope | Status |
|---|---|---|
| 0 | Database on DynamoDB, local podman stack | Done |
| 1 | Engine and backtest correctness | Done, accepted 2026-12-22 |
| 2 | Live readiness on Binance testnet | Code complete; authenticated testnet run pending (needs keys) |
| 3 | AWS ECS Fargate | Not started (needs decisions D5–D9) |

## Requirement 1 – Free, managed-friendly database (Phase 0)
**User story:** As the bot owner, I want the bot to store its state in DynamoDB, so that I do not run or pay for a MySQL server and the bot fits ECS Fargate.

Acceptance criteria:
1. WHEN the bot starts THEN it SHALL use DynamoDB for grid state, OHLCV + indicators, spot orders, futures orders, account balances and logs.
2. WHEN `DYNAMODB_ENDPOINT_URL` is set THEN the bot SHALL use that endpoint (DynamoDB Local); WHEN it is unset THEN the bot SHALL use the regional AWS endpoint.
3. WHEN `DYNAMODB_AUTO_CREATE=true` THEN missing tables SHALL be created with on-demand billing; WHEN `false` THEN the bot SHALL not call CreateTable.
4. Table names SHALL be prefixed with `DYNAMODB_TABLE_PREFIX` so backtest and live data can be isolated.
5. Repository method names and return shapes SHALL stay compatible with the strategy code.

## Requirement 2 – Local stack in podman (Phase 0)
**User story:** As a developer, I want one command to run a backtest locally in containers, so that I can test without AWS.

Acceptance criteria:
1. The image SHALL build for `linux/arm64` with podman, run as a non-root user, and not contain the corporate CA bundle.
2. `podman-compose up -d dynamodb` + `podman-compose run --rm bot` SHALL run a full backtest against DynamoDB Local and exit 0.

## Requirement 3 – Reliable tests (Phase 1)
**User story:** As a developer, I want the unit tests to run and pass, so that every fix is protected against regressions.

Acceptance criteria:
1. The test suite SHALL run without a database or network (fakes only).
2. Every Phase 1 fix SHALL have a regression test that fails on the pre-fix code and passes after the fix (where testable with fakes).
3. All tests SHALL pass before Phase 1 is accepted.

## Requirement 4 – Correct indicators (Phase 1)
**User story:** As the bot owner, I want ATR/EMA computed from the correct, ordered history, so that spacing, trend and hedge decisions are based on real market state.

Acceptance criteria:
1. WHEN backtesting THEN each bar SHALL see a rolling window of the previous `BACKTEST_HISTORY_BARS` (default 250) rows, ending at the previous bar.
2. WHEN history comes from the database THEN it SHALL be sorted oldest-first and SHALL exclude a stored copy of the current bar.

## Requirement 5 – Safe recenter behavior (Phase 1)
**User story:** As the bot owner, I want a downtrend recenter to wait for real hedge profit, so that the bot does not sell all spot at the low on the same bar.

Acceptance criteria:
1. WHILE a downtrend recenter is pending THEN the bot SHALL NOT start another recenter.
2. A pending recenter SHALL be fulfilled only on a later bar than the one that created it AND only when hedge PnL > 0.
3. IF the downtrend recenter could not open a hedge THEN the bot SHALL keep the current grid and not leave a pending recenter (decision D1).
4. WHEN the hedge is closed for any reason THEN any pending recenter SHALL be cleared.

## Requirement 6 – Correct hedge records and paper accounting (Phase 1)
**User story:** As the bot owner, I want hedge orders and balances recorded once and correctly, so that backtest PnL and equity can be trusted.

Acceptance criteria:
1. Each hedge leg SHALL be written to `futures_orders` exactly once, with side `SELL`.
2. WHEN a hedge is closed THEN every leg SHALL be marked `CLOSED` with its own realized PnL.
3. Hedge PnL SHALL be credited to the futures wallet only (spot and futures are separate wallets).
4. Equity SHALL equal spot cash + reserve + spot market value + futures wallet (free margin + locked margin + unrealized hedge PnL). At the first snapshot, equity SHALL equal initial capital minus fees paid.
5. Every paper spot sell path (grid TP, recenter up/down/full, rebalance, emergency cut) SHALL credit cash and realized PnL the same way.
6. Backtest mock hedge orders SHALL use `SELL` to open and `BUY` to close; a failed open SHALL return no fill.

## Requirement 7 – Isolated, reproducible backtests (Phase 1)
**User story:** As a developer, I want each backtest run to start from a clean state, so that results are reproducible and not polluted by older runs or live data.

Acceptance criteria:
1. In backtest mode, in-memory capital SHALL be the source of truth (no balance reads from the database).
2. WHEN `BACKTEST_RESET=true` (default) THEN a backtest SHALL clear its own tables at start, and SHALL only clear tables whose prefix starts with `backtest`.
3. Running the same backtest twice SHALL give the same trades.

## Requirement 8 – Correct records and configuration (Phase 1)
Acceptance criteria:
1. Backtest SELL records SHALL store the sell price and the bar time.
2. Live hedge balance snapshots SHALL call the balance repo with its required arguments.
3. The `logger` passed to a strategy SHALL be used.
4. Grid rows and balance snapshots SHALL use the bar time in UTC.
5. Backtest SHALL read `INITIAL_CAPITAL`, `GRID_LEVELS`, `ATR_MULTIPLIER`, `RESERVE_RATIO` from env, with the previous hardcoded values as defaults.

## Requirement 9 – Live readiness (Phase 2, code complete; criterion 7 pending)
**User story:** As the bot owner, I want live mode to run safely on Binance testnet/demo, so that I can trust it before using real money.

Acceptance criteria (summary, detailed in design §3):
1. Order responses SHALL be parsed without raising after an order has been placed.
2. Positions SHALL be created only from confirmed fills. With MARKET orders (D10) no orders rest on the book, so there is nothing to cancel.
3. Quantities and prices SHALL respect exchange precision and minimum notional.
4. Positions and hedge state SHALL survive a restart.
5. Live mode SHALL run a WebSocket candle loop and stop cleanly on SIGTERM.
6. The exchange environment SHALL be selectable (`testnet` / `mainnet`, default testnet); mainnet SHALL require `ALLOW_MAINNET=true` and explicit user approval. (`demo` needs a newer ccxt.)
7. A testnet/demo run SHALL last ≥ 24 h without crash, including a restart.

## Requirement 10 – AWS ECS Fargate (Phase 3, not started)
**User story:** As the bot owner, I want the bot on ECS Fargate at low cost, so that it runs without my laptop.

Acceptance criteria (summary, detailed in design §4):
1. Infrastructure SHALL be defined as code (tool: decision D8).
2. At most one live task per symbol SHALL run at any time, including during deploys.
3. The task role SHALL be limited to the bot's tables and backtest bucket prefix; API keys SHALL come from a secret store.
4. A backtest task SHALL run on Fargate and match local results for the same CSV.
5. Mainnet deployment SHALL require explicit user approval.
