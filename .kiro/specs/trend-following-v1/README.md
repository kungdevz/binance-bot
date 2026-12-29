# Spec: Pure Trend-Following Bot v1 (long-only spot, asymmetric Donchian + Chandelier ATR, USDT Earn)
Source: [docs/TREND_FOLLOWING_V1_SPEC.md](../../../docs/TREND_FOLLOWING_V1_SPEC.md) (locked math, T1 to T4). Branch `trend-following-v1`, worktree `.worktrees/trend-following-v1`, from `main` after the grid research was archived (NO-GO lines in `docs/BACKTEST_RESULTS.md` §11 to §14).

## Next session (handoff)
**Status (2026-12-30): T1 done.** `grid_bot/strategy/trend_v1/` has `config.py` (frozen `TrendV1Config`, SHA-256 hash over config and locked constants, `exchange_filters`, CSV guard `guard_path` / `load_hourly`) and `indicators.py` (`kaufman_er`, `daily_table`). 28 synthetic tests green. No real CSV was opened.
- Next: **T2** (`r02-sizing-trailing-engine/`): requirements, then design, then `sizing.py` and `position.py`, then `tests/test_trend_v1_r02.py`. Inputs from T1: `daily_table` columns `atr_14d`, `l_10d_prev`, `entry_signal`; config `w_max`, `f_taker`, `slippage`; `exchange_filters(symbol, period)` returns `Filters(step, min_qty, tick, min_notional)`.
- Test (per section): `rtk test uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest python -m pytest -q -p no:cacheprovider tests/test_trend_v1_r0N.py` (`rtk test` may print nothing when all pass; use `| Select-Object -Last 4` without rtk to see the count).

## Introduction
Daily trend entries (20-day Donchian breakout above SMA120 with ER14d > 0.30), 1% risk volatility sizing, initial 3 ATR stop that only ratchets up (Chandelier 3 ATR or 10-day low), idle cash in USDT Earn, two-vault ledger with a profit sweep to a cash-flow wallet. Single-coin (10,000 USDT) and 4-coin shared-cash portfolio (40,000 USDT) modes. Backtest only.

| Section | Title | Folder | Status |
|---|---|---|---|
| T1 | [Config, daily indicators and CSV guard](r01-config-indicators/requirements.md) | `r01-config-indicators/` | Done (2026-12-30) |
| T2 | [Volatility sizing and asymmetric trailing exit](r02-sizing-trailing-engine/requirements.md) | `r02-sizing-trailing-engine/` | TODO |
| T3 | [Two-vault ledger, session and metrics](r03-ledger-session-metrics/requirements.md) | `r03-ledger-session-metrics/` | TODO |
| T4 | [PLAN.md, one-shot run and verdict](r04-precommitted-verification/requirements.md) | `r04-precommitted-verification/` | TODO |

## Rules for all sections
- Zero parameter sweeps; every constant is locked in the spec. A change needs a user decision logged below first.
- T1 to T3: synthetic data only. T4: real CSVs only after `reports/trend-v1-study/PLAN.md` is committed and clean (`config.guard_path`).
- Archived packages (`harvester/`, `pyramid/`, `regime_v3/`) are never edited; pure helpers may be imported.
- One test file per section (`tests/test_trend_v1_r0N.py`); run only that file when the section is done.
- Git identity in this repo: `kungdevz` / `kungdevz@users.noreply.github.com`.

## Decisions log
- **T1-A1 (slippage):** fixed 2 bps per side times `cost_mult`, not the Harvester 3-term model. Taker fee 0.1% times `cost_mult`.
- **T1-A2 (gaps):** a UTC day needs all 24 hourly bars; incomplete days are absent and daily windows bridge the gap (same as `regime_v3`).
- **T1-A3 (ATR seed):** Wilder ATR seeded with the mean of the first 14 true ranges (first value on the 15th complete day), via `pyramid.indicators.atr_series`.
- **T1-A4 (guard scope):** every `.csv` path is refused unless a tracked, clean `reports/trend-v1-study/PLAN.md` is passed.
