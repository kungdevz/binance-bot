# T2 – Volatility sizing and asymmetric trailing exit: design
Section T2 of [trend-following-v1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
Status: done (2026-12-30).

## Files
- `grid_bot/strategy/trend_v1/sizing.py`: `floor_step`, `SizingResult` (frozen: `skipped`, `reason`, `qty`, `p_entry`, `delta_stop`, `stop_0`, `r_unit`), `size_entry`.
- `grid_bot/strategy/trend_v1/position.py`: `FLAT_EARN`, `LONG_TREND`, `ClosedTrade` (frozen), `Position`.

## Decisions
- `size_entry(e_op, c_free, open_next, atr, w_max, f_taker, slippage, flt)` is pure. `flt` is the T1 `Filters` (`step`, `min_qty`, `min_notional`). Skip reasons: `bad_atr`, `bad_input`, `below_min_qty`, `below_min_notional`.
- `floor_step` uses `Decimal(str(x))`, so the floor acts on the shortest decimal form of the float.
- `Position.enter(time, open_, high, low, sizing)` fills at `sizing.p_entry` (already includes slippage), then applies the entry-bar test. It returns a `ClosedTrade` if the bar stops it out, else `None`.
- `Position.on_bar(time, open_, high, low, close, daily=None)`. `daily` is a mapping with `atr_14d` and `l_10d_prev` and is passed only on the 23:00 bar of a complete day (the caller picks it from `daily_table`). Ratchet happens after the stop test and only if the position survived. `close` is not used by T2 logic; it is kept so T3 can mark equity.
- `bars_held` counts every bar processed while long, entry bar and exit bar included.
- Stop levels are not rounded to `tickSize`: the stop is a modelled trigger, and the fill is a market order at the modelled price. Prices are floats; all money fields follow the formulas in requirements 6 and 10 without extra rounding.
- Misuse raises `ValueError` (enter while long, enter with a skipped sizing). `on_bar` while flat returns `None`.
- Exit-on-ratchet-bar: the ratchet is a daily value and takes effect from the next bar. A stop raised at 23:00 is first tested at the 00:00 bar of the next day.
