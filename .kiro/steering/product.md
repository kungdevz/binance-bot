# Product: Binance Grid Bot

Spot grid bot for Binance (BNB/BTC/ETH). Two strategies:
- **Current engine** (`BaseGridStrategy`): USDT-only, lower-only grid with ATR spacing and a short-futures hedge. Backtest and live.
- **Pyramid VWAP-ATR-ADX grid** (`.kiro/specs/pyramid-grid/`, from `docs/CEX_Crypto_Weekly_Grid_Complete_Manual_EN.md`): being built, backtest only.

## Current engine in one paragraph
Capital is 100% USDT. The bot builds a lower-only grid (BUY levels below the current price), spaced by `ATR14 * atr_multiplier`. When price hits a level it buys; each position sells at `entry + spacing`. When price falls into the danger zone or breaks below the lowest grid while EMAs confirm a downtrend, it opens a short futures hedge and uses hedge profit to cut losing spot positions. The grid recenters on drift (> `drift_k` spacings) or when > 70% of levels are filled, with different paths for up / down / sideways trends; a downtrend recenter always rebuilds the grid at the current price. A recovery mode stops new buys after a hedge stop-loss with deep drawdown.

## Current engine options (opt-in; defaults keep the original behavior)
- `recenter_mode` = `liquidate` (default) | `carry` (full recenter keeps losing spot) | `carry_all` (also no downtrend half-sell).
- `of_gate` = `off` (default) | `buy` (buy only while price is in the Volume Profile value area with balanced taker pressure) | `exit` (also sell all spot on a breakdown) | `fp_buy` / `fp_exit` (tick footprint; **backtest only**, needs `fp_*` columns).
- `hedge_enabled` = `true` (default) | `false` (spot-only: never opens a short; the futures share goes to the spot grid, 70% instead of 40% of capital).
- `spacing_mode` = `atr` (default) | `vp` (levels inside the Volume Profile value area).
- `tp_spacings` = `1` (default): take profit at `entry + tp_spacings × spacing`.
- Backtests can price the hedge from perpetual candles and settle funding (`FUTURES_OHLCV_FILE`, `FUNDING_FILE`).
- Do not change these defaults without explicit user approval.

## Pyramid grid rule exception
The Pyramid grid may start holding coin: starting coin share X is a setting (default 0.5, 0 allowed). The "capital is 100% USDT" rule applies to the current engine only. Pyramid results are always compared with holding X in coin plus cash.

## What the research found (all numbers and charts: `docs/BACKTEST_RESULTS.md`; per study: `reports/README.md`)
- No variant of the current engine is profitable on average, in-sample (2024-12 → 2026-12, 69 blocks) or out-of-sample (2021-12 → 2024-12, 108 blocks).
- Losses come from forced spot sells on recenter; the grid's own take-profits (≈ 14–16 USDT per month on 1,000 USDT) are smaller than those losses. Down markets decide the result.
- Best candidates (post-fix, out-of-sample mean per 30-day block vs default −1.74%): `liquidate + gate:buy + tp2` −1.02% (lowest risk, live-capable), `carry_all + gate:buy + tp2` −1.05%, `carry_all + tp2` −1.21% (deepest tails).
- Gains come mostly from trading less; a time-shifted placebo gets most of the footprint gate's gain. At equal spot capital the hedge adds nothing measurable.
- Continuous 5-year runs (2021-12 → 2026-12): every variant loses 19–37%; worse than holding BNB or BTC, better than holding ETH.

## Modes
- `backtest`: CSV OHLCV, simulated fills, in-memory capital is the source of truth.
- `live`: real orders via ccxt (Binance spot + USDT-M futures), exchange balances are the source of truth. Current engine only.

## Safety rules (always apply)
- Never place real-money orders, enable live mode against mainnet, or deploy a live service without explicit user approval in the conversation.
- Order of rollout: unit tests green → backtest validated → Binance testnet/demo → mainnet (user approval).
- Exactly one live bot instance per symbol at any time (no parallel tasks during deploys).
- API keys come from env / secret store only. Never log, print, or commit them.
- This development Mac must not connect to the Binance testnet/mainnet (user instruction). Do not run `bot-live`, `preflight` or other exchange calls from here.

## Current plan and status
Specs: `.kiro/specs/stabilize-and-deploy/` (engineering phases 0–3), `.kiro/specs/strategy-research/` (current-engine studies R1–R10), `.kiro/specs/pyramid-grid/` (Pyramid grid R1–R12). Change history: `CHANGELOG.md`.
- Phase 0 (DynamoDB + podman stack) and Phase 1 (engine/backtest correctness) done; engine fixes F18–F25 done 2026-12-23.
- Phase 2 (live readiness): code complete. The ≥ 24 h testnet run is **handed off to another machine** (`docs/TESTNET_RUNBOOK.md`); waiting for its results, then user acceptance.
- Pyramid grid: R1 in progress (spec written), R2–R12 not started.
- Open decisions: D16 (default variant / next step for the current engine), D19 (live retry cap and alert for a failed hedge close).
- Phase 3 (AWS ECS Fargate) needs D5–D9.
- Each phase starts only after the user accepts the previous one.

## Change tracking (always apply)
- Every code or config change gets an entry in `CHANGELOG.md` under the current `[Unreleased]` section: what changed, why, files, verification.
- Behavior changes that alter backtest results must be called out with before/after numbers.
- Keep spec `tasks.md` checkboxes and status tables in sync with the work.
- When a study changes the overall picture, update `docs/BACKTEST_RESULTS.md`.

## Spec layout (user preference, 2026-12-23; use for every new spec)
- One folder per spec under `.kiro/specs/<spec>/`, with a `README.md` holding the intro, an index table (section, title, folder, status) and the out-of-scope list.
- One sub-folder per requirement section, numbered with two digits so they sort: `r01-<slug>/` … `r12-<slug>/`.
- Each section folder holds only that section's documents: `requirements.md`, `design.md`, `tasks.md`, each starting with a link line to the README and its two sibling files.
- Section Rn is implemented by Task n. Keep sections small (one module or one study each).
- Update the section's `tasks.md` checkboxes and the README status column as work progresses.
- Write requirements, then design, then code (the design entry comes before the implementation).
