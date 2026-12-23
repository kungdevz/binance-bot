# Product: Binance Grid Bot

USDT-only spot grid bot with a short-futures hedge and ATR-based spacing.

## Strategy in one paragraph
Capital is 100% USDT. The bot builds a lower-only grid (BUY levels below the current price), spaced by `ATR14 * atr_multiplier`. When price hits a level it buys; each position sells at `entry + spacing`. When price falls into the danger zone or breaks below the lowest grid while EMAs confirm a downtrend, it opens a short futures hedge and uses hedge profit to cut losing spot positions. The grid recenters on drift (> `drift_k` spacings) or when > 70% of levels are filled, with different paths for up / down / sideways trends. A recovery mode stops new buys after a hedge stop-loss with deep drawdown.

## Strategy options (opt-in; defaults keep the original behavior)
- `recenter_mode` = `liquidate` (default) | `carry` (full recenter keeps losing spot) | `carry_all` (also no downtrend half-sell).
- `of_gate` = `off` (default) | `buy` (buy only while price is in the Volume Profile value area with balanced taker pressure) | `exit` (also sell all spot on a breakdown) | `fp_buy` / `fp_exit` (tick footprint: on after absorption near VAL, off on stacked imbalances; **backtest only**, needs `fp_*` columns).
- `hedge_enabled` = `true` (default) | `false` (spot-only: never opens a short; the futures share goes to the spot grid, 70% instead of 40% of capital).
- `spacing_mode` = `atr` (default) | `vp` (levels inside the Volume Profile value area, spacing = (VAH − VAL) / levels, recenter when the value area moves).
- `tp_spacings` = `1` (default): take profit at `entry + tp_spacings × spacing`.
- Backtests can price the hedge from perpetual candles and settle funding (`FUTURES_OHLCV_FILE`, `FUNDING_FILE`).
- Do not change these defaults without explicit user approval.

## What the research found (details: `.kiro/specs/strategy-research/`, `reports/README.md`)
- **All results with charts: `docs/BACKTEST_RESULTS.md`.** Continuous 5-year runs (2021-12 → 2026-12): every variant loses 19–37%; default ≈ −37% on BNB/BTC/ETH; worse than holding BNB or BTC, better than holding ETH (−63%).
- **Out-of-sample check (2026-12-23, `reports/holdout-2022-2024/`):** on 108 older blocks (2021-12 → 2024-12) the candidates beat the default by the same margin as in-sample: `liquidate + gate:buy + tp2` −1.02% vs default −1.74% (worst −8.10%), `carry_all + tp2` −1.21% (worst −14.76%), `carry_all + gate:buy + tp2` −1.05%. Still no variant profitable on average.
- **Engine fixes F18/F19 (2026-12-23)** changed hedged results; post-fix numbers are in `reports/README.md` §9. Earlier numbers below are pre-fix unless marked. Post-fix: default −2.24% (worst −10.69%); best mean `carry_all + gate:buy + tp2` −1.43% (worst −15.97%); `liquidate + gate:buy + tp2` −1.48% (worst −9.43%); spot-only at the same 400 USDT grid ≈ default (hedge adds nothing measurable).
- No tested variant is profitable on average over 72 non-overlapping 30-day blocks (BNB/BTC/ETH, 2024-12 → 2026-12).
- Losses come from forced spot sells on recenter; the hedge is too small and closes too early to offset them; the grid's own take-profits are small.
- Best average: `carry_all` (−1.67%, worst −13.98%). Lowest risk: `liquidate + gate:buy` (−1.75%, worst −6.41%). Candle-level order-flow exits lose.
- Perpetual basis and funding are not material at the current hedge size.
- Tick footprint (BNB only): `liquidate + fp_buy` −0.82%, worst −2.54% (best so far), but a time-shifted placebo gets most of that — the gain is mainly from trading less (gate off on 81% of bars). Footprint exits sell near lows.
- Every gate reduces losses by staying out; none makes the grid itself profitable. The grid's per-trade edge is the binding problem.
- Spot-only (no hedge) does not help: best spot-only variant `carry_all + gate:buy + vp + nohedge + tp2` −2.30% vs default −2.25%, worst −24.35% vs −8.61%. Value-area spacing ≈ ATR spacing (much worse with `liquidate`); a 2-spacing take profit adds only +0.2 to +0.35 pp. The hedge limits down-market losses.
- Take profit at 2 spacings with the hedge on: +0.2 pp per block (most blocks better, down blocks unchanged) by trading less. Best: `carry_all + tp2` −1.49% (worst −13.94%); `liquidate + gate:buy + tp2` −1.57% (worst −6.23%, live-capable); BNB `liquidate + fp_buy + tp2` −0.73%.

## Modes
- `backtest`: CSV OHLCV, simulated fills, in-memory capital is the source of truth.
- `live`: real orders via ccxt (Binance spot + USDT-M futures), exchange balances are the source of truth.

## Safety rules (always apply)
- Never place real-money orders, enable live mode against mainnet, or deploy a live service without explicit user approval in the conversation.
- Order of rollout: unit tests green → backtest validated → Binance testnet/demo → mainnet (user approval).
- Exactly one live bot instance per symbol at any time (no parallel tasks during deploys).
- API keys come from env / secret store only. Never log, print, or commit them.

## Current plan and status
Specs: `.kiro/specs/stabilize-and-deploy/` (engineering phases 0–3) and `.kiro/specs/strategy-research/` (backtest study, R1–R7). Each has `requirements.md`, `design.md`, `tasks.md`. Change history: `CHANGELOG.md`.
- Phase 0 (DynamoDB + podman stack): done.
- Phase 1 (engine/backtest correctness): done, accepted 2026-12-22 (D1, D2 confirmed). Branch `feat/dynamodb-phase1-fixes`.
- Phase 2 (live readiness): code complete 2026-12-22 (D4 cap, D10 MARKET orders, D11 env guard). The authenticated testnet run ≥ 24 h is **handed off to another machine** (`docs/TESTNET_RUNBOOK.md`); waiting for its results, then user acceptance.
- This development Mac must not connect to the Binance testnet/mainnet (user instruction). Do not run `bot-live`, `preflight` or other exchange calls from here.
- Strategy research (`.kiro/specs/strategy-research/`): R1–R6 done 2026-12-22, R8 (tick footprint, BNB), R9 (spot-only, value-area spacing, wider TP) and R10 (hedge on + tp2) done 2026-12-23. **Open: D16 next step** (design §5) and **D1-repeat** (apply the spot-only downtrend grid rebuild to the default mode; changes default results).
- Phase 3 (AWS ECS Fargate) needs D5–D9.
- Each phase starts only after the user accepts the previous one.

## Change tracking (always apply)
- Every code or config change gets an entry in `CHANGELOG.md` under the current `[Unreleased]` section: what changed, why, files, verification.
- Keep `tasks.md` checkboxes and the status table in `design.md` §0 in sync with the work.
- Behavior changes that alter backtest results must be called out with before/after numbers.
