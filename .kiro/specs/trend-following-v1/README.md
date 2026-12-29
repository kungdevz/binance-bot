# Spec: Pure Trend-Following Bot v1 (long-only spot, asymmetric Donchian + Chandelier ATR, USDT Earn)
Source: [docs/TREND_FOLLOWING_V1_SPEC.md](../../../docs/TREND_FOLLOWING_V1_SPEC.md) (locked math, T1 to T4). Branch `trend-following-v1`, worktree `.worktrees/trend-following-v1`, from `main` after the grid research was archived (NO-GO lines in `docs/BACKTEST_RESULTS.md` §11 to §14).

## Next session (handoff)
**Status (2026-12-30): T1, T2 and T3 done.** `grid_bot/strategy/trend_v1/` now also has `ledger.py` (`Ledger`: `C_op`, monotonic `W_cf`, pending Earn, month-end split, +3R sweep, book and coin gaps), `session.py` (`TrendV1Session(cfg, filters=None).run(frames, daily=None)` returns `RunResult`; `align_frames`) and `metrics.py` (`run_metrics`, `buy_and_hold`, `gates`). 106 synthetic tests green (r01 28, r02 35, r03 43). No real CSV was opened.
- Next: **T4** (`r04-precommitted-verification/`): requirements, then design, then `reports/trend-v1-study/PLAN.md` committed and clean BEFORE any real CSV is opened (`config.guard_path` / `load_hourly(path, plan_path)` enforce it), then the runner, the one-shot runs, `SUMMARY.md`, `docs/BACKTEST_RESULTS.md` section and tests. The PLAN must fix: data files and coins, window and `score_from` (the first 120 complete days warm up the indicators; `run_metrics(res, frames, score_from)`), configs and hashes (single and portfolio; `cost_mult` 1.0 and 1.5 at `r_earn` 0.035, diagnostic `r_earn` 0.0), the 5 gates, the one-shot rule (rerun only with `--force --reason`), and a decision on hold-out file names. Open points for the user: which coins and span (single-coin runs per coin plus the 3 or 4 coin portfolio), whether `score_from` is 120 days after the first common bar, and whether the 3-coin `w_max` stays 0.25.
- T3 API: `TrendV1Config(mode, symbols, period, r_earn, cost_mult)` (portfolio = 3 or 4 coins in order BTC, ETH, BNB, SOL; `C_0` 10,000 per coin). `res = TrendV1Session(cfg).run(frames)`; `m = run_metrics(res, frames, score_from)`; `gates(base_m, stress_m)` needs `cost_mult` 1.0 and 1.5 runs. Frames of a portfolio must share the same `Time` index (use `align_frames`). `res.tel` hourly telemetry, `res.trades`, `res.events`, `res.skips`, `res.errors`.
- Test (per section): `uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest python -m pytest -q -p no:cacheprovider tests/test_trend_v1_r0N.py > <temp>\log 2>&1`, then read the tail of the log. Run the pytest command as its own tool call: when it shares a call with file edits, the shell has returned an empty log.
## Introduction
Daily trend entries (20-day Donchian breakout above SMA120 with ER14d > 0.30), 1% risk volatility sizing, initial 3 ATR stop that only ratchets up (Chandelier 3 ATR or 10-day low), idle cash in USDT Earn, two-vault ledger with a profit sweep to a cash-flow wallet. Single-coin (10,000 USDT) and 4-coin shared-cash portfolio (40,000 USDT) modes. Backtest only.

| Section | Title | Folder | Status |
|---|---|---|---|
| T1 | [Config, daily indicators and CSV guard](r01-config-indicators/requirements.md) | `r01-config-indicators/` | Done (2026-12-30) |
| T2 | [Volatility sizing and asymmetric trailing exit](r02-sizing-trailing-engine/requirements.md) | `r02-sizing-trailing-engine/` | Done (2026-12-30) |
| T3 | [Two-vault ledger, session and metrics](r03-ledger-session-metrics/requirements.md) | `r03-ledger-session-metrics/` | Done (2026-12-30) |
| T4 | [PLAN.md, one-shot run and verdict](r04-precommitted-verification/requirements.md) | `r04-precommitted-verification/` | TODO |

## Rules for all sections
- Zero parameter sweeps; every constant is locked in the spec. A change needs a user decision logged below first.
- T1 to T3: synthetic data only. T4: real CSVs only after `reports/trend-v1-study/PLAN.md` is committed and clean (`config.guard_path`).
- Archived packages (`harvester/`, `pyramid/`, `regime_v3/`) are never edited; pure helpers may be imported.
- One test file per section (`tests/test_trend_v1_r0N.py`); run only that file when the section is done.
- Git identity in this repo: `kungdevz` / `kungdevz@users.noreply.github.com`.

## Decisions log
- **T1-A1 (slippage), confirmed by user 2026-12-30:** fixed 2 bps per side times `cost_mult`, not the Harvester 3-term model. Taker fee 0.1% times `cost_mult`.
- **T1-A2 (gaps), confirmed 2026-12-30:** a UTC day needs all 24 hourly bars; incomplete days are absent and daily windows bridge the gap (same as `regime_v3`).
- **T1-A3 (ATR seed), confirmed 2026-12-30:** Wilder ATR seeded with the mean of the first 14 true ranges (first value on the 15th complete day), via `pyramid.indicators.atr_series`.
- **T1-A4 (guard scope), confirmed 2026-12-30:** every `.csv` path is refused unless a tracked, clean `reports/trend-v1-study/PLAN.md` is passed.
- **T2-A5 (stops), confirmed by user 2026-12-30:** not rounded to `tickSize`; `bars_held` counts entry and exit bars; a 23:00 ratchet applies from the next bar; `rtk test` replaced by plain `pytest -q` with output redirected to a log file (user, 2026-12-30).
- **T3 (user instructions 2026-12-30):** month-end Earn: `W_cf += min(0.70 * I_month, E_pre - C_0)` when `E_pre > C_0`, else all to `C_op`; +3R sweep `min(0.50 * Pi_net, E_op - C_0)`; gate 3 also needs CAGR >= 12% at 1.5x; portfolio may hold 3 coins (`C_0` 30,000) or 4 (40,000), `w_max` 0.25.
- **T3-A1 to A7 (as built, awaiting user confirmation):** see `r03-ledger-session-metrics/design.md` (pending Earn outside `E_op`; marks at open then close; `Position` split into `fill` / `gap_check` / `intrabar_check` with unchanged `enter` / `on_bar`; 3-coin `w_max` stays 0.25; gate 2 judged on the base run only, gate 5 on both; metrics span and start-equity rules).
