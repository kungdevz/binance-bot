# Product: Binance TH Spot Trend-Following Bot

Pure trend-following spot bot for Binance TH (`https://api.binance.th`): long-only, USDT pairs, no Futures / Margin / Earn (`r_earn = 0.0`). Active code: `grid_bot/strategy/trend_v1/` (backtest), `grid_bot/core/` (shared helpers), `grid_bot/db/` (SQLite persistence), `grid_bot/tools/{trend_v1_report,fetch_ohlcv}.py`. Spec: `.kiro/specs/trend-following-v1/`, `docs/TREND_FOLLOWING_V1_SPEC.md`. Infrastructure design: `docs/ARCHITECTURE_DB_AND_INFRA.md`.

**The Grid Trading era is closed and archived** in `archive/grid_era/` (code, tests, specs, docs, reports; exact original paths at git tag `archive/grid-era-final`). Lines: current engine, Pyramid VWAP-ATR-ADX, Harvester v2.0 / v2.1, Barbell, Regime v3.0. All NO-GO. Do not import from `archive/`, do not run it, do not edit it. Summary: `docs/BACKTEST_RESULTS.md` (executive table); full text: `archive/grid_era/docs/GRID_BACKTEST_RESULTS.md`.

## Safety rules (always apply)
- Never place real-money orders, enable live mode, or deploy a live service without explicit user approval in the conversation.
- Order of rollout: unit tests green → backtest validated → paper / shadow mode on public `api.binance.th` data (`mode = 'PAPER'`; Binance TH has no testnet) → live (user approval).
- Exactly one bot instance per symbol set at any time.
- API keys come from env / secret store only. Never log, print, or commit them. Live key: `Read + Spot Trading`, withdrawal disabled, static IPv4 whitelist.
- This development computer may fetch public market data (fapi/api exchangeInfo, data.binance.vision). Anything authenticated, testnet or live (bot-live, preflight, order or account endpoints) needs explicit user approval in the conversation.

## Status
- Trend v1: T1–T4 done; one-shot study 2026-12-30 NO-GO (P1 CAGR 13.3% < 15%, P2 4.2% and Calmar 0.56; MDD ≤ 7.6%); line closed (`docs/BACKTEST_RESULTS.md` §1). Its spans are spent: a change of risk unit, stop width or `w_max` is a new line with its own PLAN.
- Foundation v2.0 (2026-12-30): grid code archived; shared helpers in `grid_bot/core/`; SQLite store `grid_bot/db/trend_store.py` + `tests/test_trend_db.py`; infrastructure design written, nothing deployed.
- Trend v2 (weekly dual-momentum rotation, branch `trend-v2-dual-momentum`): M1-M3 done; one-shot study 2026-12-30 NO-GO, 0/3 decisive cohorts passed (U1 -5.0% CAGR, C1 37.7% CAGR but MDD 24.9% > 20%, C2 0.1% CAGR; MDD 30-37% on 2021-2026); line closed (`docs/BACKTEST_RESULTS.md` §2). Its spans are spent: a change of weights, lookbacks, `K_max`, vol target, band or stop width is a new line with its own PLAN.
- Trend v1 paper runner (branch `feature/binance-th-paper`, merged to `main` at `43ca9e1`, tags `trend-v1-paper-v1.0`/`v1.1`, spec `.kiro/specs/trend-v1-paper/`): read-only public `api.binance.th` client, `grid_bot/tools/trend_v1_paper.py` `init|step|status`, profiles `trend_v1_r10` / `trend_v1_r20` in one SQLite file (`mode = 'PAPER'`). Live since 2026-12-30: first `init` done, hourly GitHub Actions run, state on branch `paper-state`. Graduation thresholds approved: at least 90 days running and at least 8 closed positions per profile, plus user review. Exactly one instance per symbol set: do not run a second `init`/`step` against another database.
- channel_v1 (Regime-Gated Keltner Range-Bounce sleeve, branch `feature/channel-v1-study`, tag `v2.2-channel-v1-closed-nogo`, spec `.kiro/specs/channel-v1-study/`): **Closed NO-GO**. Attempt 1 (2026-12-30) opened 0 trades in 12 runs: midline R:R algebra capped at 2 (the 1.80 hurdle needed entry within 0.07 ATR of the band) and bull-regime RSI never below 35 on regime days. Attempt 2 (in place, constants chosen after a daily-table diagnostic, so not out-of-sample for BTC and SOL) traded 13 (`1D_PURE`) and 40 (`HYBRID_1D_4H`) times in P2 but failed C1: `1D_PURE` P2 PF 1.05 / 1.00 (needs 1.35 / 1.20, 9 of 13 exits were stops), `HYBRID_1D_4H` P1 PF 1.08 and median win 3.3% < 3.5%, P3 negative in both modes. The 70/30 split cost CAGR (13.3% to 10.1% in P1, 4.2% to 3.0% in P2; channel sleeve earned 416 and 35 USDT) and the `1D_PURE` C4 pass was a low-exposure artifact (Calmar +0.0001 to +0.01). Its spans are spent: a change of regime, band, RSI, stop or R:R is a new line with its own PLAN and must not be presented as out-of-sample (`docs/BACKTEST_RESULTS.md` §3). Forensic audit (§3.6): implementation verified against an independent recomputation; 76-78% of P2 + P3 losing trades were structural breakdowns through SMA120 (7 of 9, 13 of 17), not stop-hunts. Decision 2026-12-30: all spot range / dip-buying research lines are closed permanently (no Double-Sweep, no `channel_v2`); 100% of capital stays with `trend_v1`.
- Next: undecided; any new line needs its own spec and a PLAN committed before any run.

## Change tracking (always apply)
- Every code or config change gets an entry in `CHANGELOG.md` under `[Unreleased]`: what changed, why, files, verification.
- Behavior changes that alter backtest results must be called out with before/after numbers.
- Keep spec `tasks.md` checkboxes and status tables in sync; update `docs/BACKTEST_RESULTS.md` when a study is added.

## Spec layout (user preference; use for every new spec)
- `.kiro/specs/<spec>/README.md`: intro, index table (section, title, folder, status), out of scope, "Next session" handoff.
- One folder per section, `r01-<slug>/` … `r12-<slug>/`, holding only `requirements.md`, `design.md`, `tasks.md`, each starting with a link line. Section Rn is Task n.
- Requirements, then design, then code. One test file per section, run only that file when the section is done.
