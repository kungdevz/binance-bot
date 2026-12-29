# Product: Binance Grid Bot

Spot grid bot for Binance (BNB/BTC/ETH). Two strategies:
- **Current engine** (`BaseGridStrategy`): USDT-only, lower-only grid with ATR spacing and a short-futures hedge. Backtest and live. Options are opt-in (`recenter_mode`, `of_gate`, `hedge_enabled`, `spacing_mode`, `tp_spacings`); do not change their defaults without explicit user approval.
- **Pyramid VWAP-ATR-ADX grid** (`.kiro/specs/pyramid-grid/`, manual `docs/CEX_Crypto_Weekly_Grid_Complete_Manual_EN.md`): built (R1–R11), backtest only; **research closed as NO-GO on 2026-12-24** (`docs/BACKTEST_RESULTS.md` §11). It may start holding coin (share X, default 0.5, 0 allowed); the "capital is 100% USDT" rule applies to the current engine only. Pyramid results are always compared with holding X in coin plus cash.
- **Pure cash-flow harvester v2.0 / v2.1** (`grid_bot/strategy/harvester/`, specs `.kiro/specs/cashflow-harvester/`, `.kiro/specs/harvester-v2-1/`): spot-only LIFO grid, backtest only; **closed as NO-GO on 2026-12-25** (`docs/BACKTEST_RESULTS.md` §12). Hold-out sets never loaded.
- **Pure Trend-Following v1** (`grid_bot/strategy/trend_v1/`, spec `.kiro/specs/trend-following-v1/`, `docs/TREND_FOLLOWING_V1_SPEC.md`, tool `grid_bot/tools/trend_v1_report.py`): long-only spot, asymmetric Donchian 20d / 10d + Chandelier 3 ATR, 1% risk sizing, no Earn (Binance TH), backtest only; **closed as NO-GO on 2026-12-30** (`docs/BACKTEST_RESULTS.md` §15). Branch `trend-following-v1`, not merged to `main`.
- **Barbell portfolio** (`.kiro/specs/barbell-portfolio/`, `grid_bot/tools/barbell_report.py`): Pyramid sleeve (40%) + Harvester v2.1 sleeve (60%), 100,000 USDT, continuous, backtest only; **closed as NO-GO on 2026-12-28** (`docs/BACKTEST_RESULTS.md` §13). B3 (live configs, runbook) skipped. Pyramid has an opt-in `profit_to_wallet` (default 1.0).

Research results: `docs/BACKTEST_RESULTS.md` (summary: no current-engine variant is profitable on average). Project layout: `#structure`. Commands and coding rules: `tech.md` (loaded for Python files, or `#tech`).

## Safety rules (always apply)
- Never place real-money orders, enable live mode against mainnet, or deploy a live service without explicit user approval in the conversation.
- Order of rollout: unit tests green → backtest validated → Binance testnet/demo → mainnet (user approval).
- Exactly one live bot instance per symbol at any time.
- API keys come from env / secret store only. Never log, print, or commit them.
- This development computer may fetch public market data (fapi/api exchangeInfo, data.binance.vision). Anything authenticated, testnet or live (bot-live, preflight, order or account endpoints) needs explicit user approval in the conversation.

## Status (next steps: `.kiro/specs/pyramid-grid/README.md`, section "Next session")
- Specs: `.kiro/specs/stabilize-and-deploy/` (phases 0–3, fixes F1–F25), `.kiro/specs/strategy-research/` (current-engine studies), `.kiro/specs/pyramid-grid/` (Pyramid grid R1–R12), `.kiro/specs/barbell-portfolio/` (closed NO-GO).
- Phases 0–1 done; Phase 2 code complete, the ≥ 24 h testnet run is handed off to another machine (`docs/TESTNET_RUNBOOK.md`). Phase 3 (AWS ECS Fargate) needs D5–D9. Each phase starts only after the user accepts the previous one.
- Pyramid grid: R1–R11 done; studies 1 and 3 NO-GO, hold-out not run; line closed (R12 docs only).
- Barbell portfolio: B1–B2 done, B2 NO-GO (yield 2.1–3.4% vs 6%, MDD 31% vs 25%); B3 skipped; line closed.
- Regime v3.0 (.kiro/specs/regime-cashflow-v3/): R1–R5 done; one-shot hold-outs 2026-12-29 NO-GO (c1 1/3, c2 0/3, c3 0/8 coins GO; docs/BACKTEST_RESULTS.md §14); line closed.
- Trend v1 (.kiro/specs/trend-following-v1/): T1–T4 done; one-shot study 2026-12-30 NO-GO (P1 CAGR 13.3% < 15%, P2 4.2% and Calmar 0.56; MDD ≤ 7.6%); line closed, branch awaiting user review before any merge.
- Open decisions: D16 (current engine default / next step), D19 (live retry cap and alert for a failed hedge close).

## Change tracking (always apply)
- Every code or config change gets an entry in `CHANGELOG.md` under `[Unreleased]`: what changed, why, files, verification.
- Behavior changes that alter backtest results must be called out with before/after numbers.
- Keep spec `tasks.md` checkboxes and status tables in sync; update `docs/BACKTEST_RESULTS.md` when a study changes the overall picture.

## Spec layout (user preference; use for every new spec)
- `.kiro/specs/<spec>/README.md`: intro, index table (section, title, folder, status), out of scope, "Next session" handoff.
- One folder per section, `r01-<slug>/` … `r12-<slug>/`, holding only `requirements.md`, `design.md`, `tasks.md`, each starting with a link line. Section Rn is Task n.
- Requirements, then design, then code. One test file per section, run only that file when the section is done.
