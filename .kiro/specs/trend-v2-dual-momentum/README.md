# Spec: Trend v2, weekly dual-momentum rotation (long-only spot, Binance TH)
Source: [docs/TREND_V2_DUAL_MOMENTUM_SPEC.md](../../../docs/TREND_V2_DUAL_MOMENTUM_SPEC.md) (locked math). Branch `trend-v2-dual-momentum`, worktree `.worktrees/trend-v2-dual-momentum`, from `main` at `bb4fd89`.

## Next session (handoff)
**Status (2026-12-30): M1 to M3 done. Line closed as NO-GO, 0/3 decisive cohorts** (`docs/BACKTEST_RESULTS.md` section 2, `reports/trend-v2-study/SUMMARY.md`). Run-set hash `9744ddb1f9688e839672a2304e218e24b99f19e4606616f2217d72d59a8980d5` (PLAN commit `bbd338e`), 10 runs, 0 errors, gaps at most 3.0e-10, 0 fills before `score_from`.
- Result: U1 CAGR -5.0% / MDD 36.0%; C1 CAGR 37.7%, Calmar 1.51, PF 2.81, MDD 24.9% (fails G1 only); C2 CAGR 0.1% / MDD 30.4%; A1 3.7% / 33.8%; F1 -1.1% / 18.2%.
- Branch `trend-v2-dual-momentum` is not merged; `main` is untouched until the user reviews the results.
- Do not re-tune on these spans. A change of weights, lookbacks, `K_max`, volatility target, band or stop width is a new line with its own PLAN.
- Test: `uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest python -m pytest -q -p no:cacheprovider tests/test_trend_v2_r01.py tests/test_trend_v2_r02.py tests/test_trend_v2_r03.py > <temp>\log 2>&1` as its own tool call, then read the log tail.

## Introduction
Weekly rotation into the top 2 of 11 USDT spot coins by horizon-scaled dual momentum (30d and 90d), gated by positive momentum and close above SMA100, volatility-targeted weights, 10% churn band, Chandelier emergency stop, two-vault profit sweep. Backtest only.

| Section | Title | Folder | Status |
|---|---|---|---|
| M1 | [Momentum allocator](r01-momentum-allocator/requirements.md) | `r01-momentum-allocator/` | Done |
| M2 | [Session, stops, ledger, metrics](r02-session-stops-metrics/requirements.md) | `r02-session-stops-metrics/` | Done |
| M3 | [One-shot study](r03-one-shot-study/requirements.md) | `r03-one-shot-study/` | Done (2026-12-30): NO-GO, see `docs/BACKTEST_RESULTS.md` section 2 |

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
- **M3 (user, 2026-12-30):** cohorts U1, C1, C2 decisive and A1, F1 informational; `score_from` = day after the 100th complete day of the earliest-listed coin (F1: 2025-12-22); zero fills before `score_from`; `--data-dir` points at the root checkout's `data/`; A1 and F1 share config hashes by design. PLAN approved and run once; verdict NO-GO.
