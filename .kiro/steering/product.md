# Product: Binance Grid Bot

USDT-only spot grid bot with a short-futures hedge and ATR-based spacing.

## Strategy in one paragraph
Capital is 100% USDT. The bot builds a lower-only grid (BUY levels below the current price), spaced by `ATR14 * atr_multiplier`. When price hits a level it buys; each position sells at `entry + spacing`. When price falls into the danger zone or breaks below the lowest grid while EMAs confirm a downtrend, it opens a short futures hedge and uses hedge profit to cut losing spot positions. The grid recenters on drift (> `drift_k` spacings) or when > 70% of levels are filled, with different paths for up / down / sideways trends. A recovery mode stops new buys after a hedge stop-loss with deep drawdown.

## Modes
- `backtest`: CSV OHLCV, simulated fills, in-memory capital is the source of truth.
- `live`: real orders via ccxt (Binance spot + USDT-M futures), exchange balances are the source of truth.

## Safety rules (always apply)
- Never place real-money orders, enable live mode against mainnet, or deploy a live service without explicit user approval in the conversation.
- Order of rollout: unit tests green → backtest validated → Binance testnet/demo → mainnet (user approval).
- Exactly one live bot instance per symbol at any time (no parallel tasks during deploys).
- API keys come from env / secret store only. Never log, print, or commit them.

## Current plan and status
Spec: `.kiro/specs/stabilize-and-deploy/` (`requirements.md`, `design.md`, `tasks.md`). Change history: `CHANGELOG.md`.
- Phase 0 (DynamoDB + podman stack): done.
- Phase 1 (engine/backtest correctness): done, accepted 2026-12-22 (D1, D2 confirmed). Branch `feat/dynamodb-phase1-fixes`.
- Phase 2 (live readiness): code complete 2026-12-22 (D4 cap, D10 MARKET orders, D11 env guard). The authenticated testnet run ≥ 24 h is **handed off to another machine** (`docs/TESTNET_RUNBOOK.md`); waiting for its results, then user acceptance.
- This development Mac must not connect to the Binance testnet/mainnet (user instruction). Do not run `bot-live`, `preflight` or other exchange calls from here.
- Strategy study 2026-12-22 (`reports/README.md`): losses come from forced recenter sells; the hedge barely offsets them; perp/funding data changes little; Option A (`recenter_mode`) helps sideways/up, hurts down. Default stays `liquidate`. Next strategy step (D13) is open.
- Phase 3 (AWS ECS Fargate) needs D5–D9.
- Each phase starts only after the user accepts the previous one.

## Change tracking (always apply)
- Every code or config change gets an entry in `CHANGELOG.md` under the current `[Unreleased]` section: what changed, why, files, verification.
- Keep `tasks.md` checkboxes and the status table in `design.md` §0 in sync with the work.
- Behavior changes that alter backtest results must be called out with before/after numbers.
