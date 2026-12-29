# Spec: Pure Trend-Following Bot v1 (long-only spot, asymmetric Donchian + Chandelier ATR, USDT Earn)
Source: [docs/TREND_FOLLOWING_V1_SPEC.md](../../../docs/TREND_FOLLOWING_V1_SPEC.md) (locked math, T1 to T4). Branch `trend-following-v1`, worktree `.worktrees/trend-following-v1`, from `main` after the grid research was archived (NO-GO lines in `docs/BACKTEST_RESULTS.md` §11 to §14).

## Next session (handoff)
**Status (2026-12-30): T1 and T2 done.** `grid_bot/strategy/trend_v1/` has `config.py`, `indicators.py` (T1), `sizing.py` (`floor_step`, `SizingResult`, `size_entry`) and `position.py` (`Position`, `ClosedTrade`, `FLAT_EARN` / `LONG_TREND`) (T2). 63 synthetic tests green (r01 28, r02 35). No real CSV was opened.
- Next: **T3** (`r03-ledger-session-metrics/`): requirements, then design, then `ledger.py` (`C_op`, monotonic `W_cf`, Earn accrual, month-end 70/30 split, 3R profit sweep), `session.py` (single and portfolio runner on a supplied hourly frame) and `metrics.py` (MDD, `I_op`, CAGR, Calmar, PF, conservation, gates), then `tests/test_trend_v1_r03.py`.
- T2 API for T3: `size_entry(e_op, c_free, open_next, atr, w_max, f_taker, slippage, flt)` returns `SizingResult` (`skipped`, `reason`). One `Position(f_taker, slippage)` per symbol: `enter(time, open_, high, low, sizing)` and `on_bar(time, open_, high, low, close, daily=None)` return a `ClosedTrade` or `None`. Pass `daily={"atr_14d", "l_10d_prev"}` only on the 23:00 bar of a complete UTC day. Entry cash out = `total_entry_cost`; exit cash in = `net_proceeds`; a stop ratcheted at 23:00 is first tested on the next bar. Entry signal for day d comes from `daily_table` row d (`entry_signal`, `atr_14d`), executed at the 00:00 open of d+1; `E_op` for sizing is the equity before the entry; `C_free` is shared cash in portfolio mode.
- Test (per section, approved 2026-12-30): plain `uv run --offline --no-project --python 3.12 --with pandas --with numpy --with pytest python -m pytest -q -p no:cacheprovider tests/test_trend_v1_r0N.py 2>&1 | Select-Object -Last 4`. `rtk test` swallows the output on Windows. If the tool shows nothing, redirect to a file and read the last lines.
## Introduction
Daily trend entries (20-day Donchian breakout above SMA120 with ER14d > 0.30), 1% risk volatility sizing, initial 3 ATR stop that only ratchets up (Chandelier 3 ATR or 10-day low), idle cash in USDT Earn, two-vault ledger with a profit sweep to a cash-flow wallet. Single-coin (10,000 USDT) and 4-coin shared-cash portfolio (40,000 USDT) modes. Backtest only.

| Section | Title | Folder | Status |
|---|---|---|---|
| T1 | [Config, daily indicators and CSV guard](r01-config-indicators/requirements.md) | `r01-config-indicators/` | Done (2026-12-30) |
| T2 | [Volatility sizing and asymmetric trailing exit](r02-sizing-trailing-engine/requirements.md) | `r02-sizing-trailing-engine/` | Done (2026-12-30) |
| T3 | [Two-vault ledger, session and metrics](r03-ledger-session-metrics/requirements.md) | `r03-ledger-session-metrics/` | TODO |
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
- **T2-A5 (stops):** not rounded to `tickSize`; `bars_held` counts entry and exit bars; a 23:00 ratchet applies from the next bar; `rtk test` replaced by plain `pytest -q` (user, 2026-12-30).
