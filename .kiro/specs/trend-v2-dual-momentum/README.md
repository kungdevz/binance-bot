# Spec: Trend v2, weekly dual-momentum rotation (long-only spot, Binance TH)
Source: [docs/TREND_V2_DUAL_MOMENTUM_SPEC.md](../../../docs/TREND_V2_DUAL_MOMENTUM_SPEC.md) (locked math). Branch `trend-v2-dual-momentum`, worktree `.worktrees/trend-v2-dual-momentum`, from `main` at `bb4fd89`.

## Next session (handoff)
**Status: M1 and M2 done.** Next is **M3** (`r03-one-shot-study`): `trend_v2_report` tool (plan / run / marker like `trend_v1_report.py`), `reports/trend-v2-study/{PLAN.md,runs.json}` committed and clean before any CSV is read, cohorts (core, combined, unseen U1 = XRP, LINK, UNI, AVAX, NEAR, AAVE, SUI), 1.0x and 1.5x runs, cash-flow audit, `results.json`, `SUMMARY.md`, section 2 of `docs/BACKTEST_RESULTS.md`. Open for the user before the PLAN: `score_from` per cohort, the start of the flat warm-up, cohort spans and CSV files, and whether orders before `score_from` are allowed.
- M2 API: `session.run_session(frames, cfg, tables=None) -> SessionResult` (telemetry, cycles, trades, skipped, errors), `metrics.compute_metrics(result, score_from, frames)`, `metrics.gates(base, stress)`, `position.Position / ClosedCycle`, `ledger.Ledger`.
- M1 API: `config.TrendV2Config` (hash, `exchange_filters`, `guard_path`), `indicators.daily_momentum_table(df_1h)`, `allocator.compute_rebalance_targets(eval_time, signals, holdings, equity, filters, symbols)`.
- A1 confirmed (user, M2 start): `CAPITAL = 10_000` is the total shared `C_0` across any multi-coin universe.
- M1 allocator uses the Sunday close as reference price; M2 re-sizes at the Monday open fill (done).
- Test: `uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest python -m pytest -q -p no:cacheprovider tests/test_trend_v2_r01.py tests/test_trend_v2_r02.py > <temp>\log 2>&1` as its own tool call, then read the log tail.

## Introduction
Weekly rotation into the top 2 of 11 USDT spot coins by horizon-scaled dual momentum (30d and 90d), gated by positive momentum and close above SMA100, volatility-targeted weights, 10% churn band, Chandelier emergency stop, two-vault profit sweep. Backtest only.

| Section | Title | Folder | Status |
|---|---|---|---|
| M1 | [Momentum allocator](r01-momentum-allocator/requirements.md) | `r01-momentum-allocator/` | Done |
| M2 | [Session, stops, ledger, metrics](r02-session-stops-metrics/requirements.md) | `r02-session-stops-metrics/` | Done |
| M3 | [One-shot study](r03-one-shot-study/requirements.md) | `r03-one-shot-study/` | Stub |

## Out of scope
Live trading, paper mode, order placement, Earn, parameter sweeps, any use of `archive/`.

## Rules for all sections
- Zero parameter sweeps; constants are locked in the spec.
- M1, M2: synthetic data only. M3: real CSVs only after `reports/trend-v2-study/PLAN.md` is committed and clean.
- Shared helpers come from `grid_bot/core/`. One test file per section. Git identity `kungdevz` / `kungdevz@users.noreply.github.com`.

## Decisions log
- **Scheduler (user, confirmed):** 23:05 UTC is a pre-close health/preview check with zero orders. Signal evaluation and `MARKET` / `STOP_LOSS_LIMIT` execution run at 00:00:05 UTC (07:00:05 ICT) after the 23:00 UTC bar closes, matching backtest `Open_{t+1}` execution.
- **M1-A1:** `plan_guard` moved to `grid_bot/core/plan_guard.py` (shared by trend_v2; trend_v1 keeps its own copy so its code fingerprint is unchanged).
- **M1-A2, confirmed by user:** a selected coin with unusable `sigma_ann` (non-positive or non-finite) gets weight 0 and is dropped. Not-executable actions (filters) are returned flagged, not dropped.
- **M1-A3, confirmed by user:** values are rounded to 12 decimals before `stepSize` flooring and before the `rebal_band` comparison; a gap of exactly 0.10 is HOLD.
- **M1-A4 (A1), confirmed by user:** `CAPITAL = 10_000.0` USDT is the total shared starting capital `C_0`.
- **M2 (user brief):** bar order, ledger sweep, metrics and gates as in `r02-session-stops-metrics`.
- **M2-A1 (as built, confirmed by user at M3 start):** orders are attempted once on the coin's next present bar, then dropped (filters or cash skip them, logged in `SessionResult.skipped`). Phases 1 to 4 mark other holdings at `Open_t`. TRIM is sized at the Monday open from `w_target`. Not-executable allocator actions are not queued. A held coin without a daily row on Sunday is sold. `bars_held` counts the entry bar and the exit bar. Trading is allowed before `score_from`; M3 decides the warm-up rule.
