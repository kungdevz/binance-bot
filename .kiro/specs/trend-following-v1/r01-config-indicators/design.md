# T1 – Config, daily indicators and CSV guard: design
Section T1 of [trend-following-v1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
Status: done (2026-12-30).

## Files
- `grid_bot/strategy/trend_v1/__init__.py`: package rules (imports archived helpers, edits none).
- `config.py`: constants, `TrendV1Config`, `exchange_filters`, `plan_is_approved`, `guard_path`, `load_hourly`, `CsvRefused`.
- `indicators.py`: `kaufman_er`, `daily_table`.

## Decisions
- Reuse `pyramid.indicators.resample_ohlcv` (keeps only 24-bar days) and `atr_series` (Wilder, seeded by the mean of the first 14 true ranges). ER and rolling windows are written here (vectorised, tested against a loop).
- Rolling windows use `shift(1)` before `rolling` so day `d` is never in `H_20d_prev` / `L_10d_prev`.
- `min_periods` equals the window, so a short history gives NaN and `entry_signal = False`.
- Guard: `plan_is_approved` runs `git ls-files --error-unmatch` and `git status --porcelain` for the PLAN file; any git failure means refused. PLAN must end in `reports/trend-v1-study/PLAN.md`.
- `load_hourly` parses `Time` as UTC, drops the timezone, sorts; no row is cut because the guard already requires an approved PLAN.
- Slippage is a fixed 2 bps per side (spec section 1), not the Harvester 3-term model.

