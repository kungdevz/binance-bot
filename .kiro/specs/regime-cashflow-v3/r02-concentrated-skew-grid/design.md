# R2 – Concentrated 9-rung ladder, ATR profit step, inventory skew: design

Section R2 of [regime-cashflow-v3](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

Status: done (2026-12-28). Code in `grid_bot/strategy/regime_v3/` (D8); Harvester and Pyramid modules imported, not edited.

## Files
- `config.py`: R2 constants (M = 9, d_max = 0.18, K = 0.5, x_init 0.20, 3 upside lots, δ_base floor 0.022 and ATR multiple 0.60, skew threshold 0.50, γ_buy 0.25, compression 0.80, δ floor 0.010).
- `ladder.py` (pure): `c_alloc`, `delta_base`, `rung_ratio`, `raw_levels`, `rung_notionals`, `upside_targets`, `check_order`, `build_ladder(p0, c_alloc, flt) -> Ladder`. Reuses `harvester.ladder.weights`, `LadderError`, and `pyramid.grid_math.floor_to / ceil_to` (Decimal rounding). Filters from `harvester.filters.get(symbol, period)` (`temporal` gives BNB tick 0.0001, D6).
- `skew.py` (pure): `q_ratio`, `skew_active`, `buy_factor`, `skewed_buy_prices`, `delta_eff`, `sell_target(p_fill, δ_lot, q, tick, exempt)`.
- `cycle.py`: `GridCycle`, the per-cycle LIFO lot state (no vaults).

## GridCycle
- `GridCycle.start(bar, open_price, slip, mu, c_op_start, atr_1d, close, flt, cost_mult)`: δ_base,0 = `delta_base(atr_1d, close)` of the decision close; C_alloc; taker buy Q = ⌊x_init / P_entry⌋ (`pyramid.fills.make_fill`, taker fee in coin); `harvester.ladder.split_base` → 3 lots + dust (`harvester.ladder.DustPool`); ladder anchored at P_0 = P_entry,0 (as Harvester v2.1). All orders created at `bar` fill from `bar + 1`.
- Working cash: the cycle starts with `cash = C_alloc − base cost`. A buy debits `qty × price`; a buy needs `cash ≥ qty × price`. A profitable close returns exactly its cost to `cash` and books the profit in a `Close` record; a loss (gap or taker exit) returns the proceeds. `pop_closes()` hands the records to R3. Cash conservation per cycle: `C_alloc − cash − Cost_held − dust cost = −Σ realized` (test).
- Rung states `ARMED_BUY`, `HOLDING_LOT`, `CANCELLED`. Upside lot states `HOLDING_BASE`, `SOLD`.
- `on_bar(bar, o, h, l, c)`: `pyramid.fills.walk_bar` with one best buy (highest eligible armed rung) and one best sell (lowest eligible resting sell), re-asked after each fill (Harvester engine pattern). Orders with `since == bar` are not eligible.
- `on_close(bar, atr_1d, close)`: stores δ_now = `delta_base(atr_1d, close)` for fills in later bars, computes q_t and re-quotes: armed / cancelled rungs → `skewed_buy_prices` from the unskewed rung prices, held downside lots → `sell_target(p_fill, δ_lot, q_t)`; upside lots untouched.
- `cancel_buys(bar)`: armed → `CANCELLED`, `frozen = True`; while frozen a sold downside lot goes to `CANCELLED`. `rearm_buys(bar)`: `CANCELLED` → `ARMED_BUY` with `since = bar`, `frozen = False`.
- `sold_out`: no held lot (downside or upside). `exit_all(bar, open_price, slip)`: taker sell of all lot coin + whole-step dust at `open × (1 − slip)`, returns `ExitResult(qty, price, proceeds S_exit, cost Cost_held, loss L_actual)`; all orders cancelled; cycle inactive.
- `armed_notional()`: Σ qty × price of armed buys (D3: excluded from Earn in R3). `cost_held()`, `coin_held()` (lots + dust), conservation counters `coin_in`, `coin_out`.

## Choices (user-confirmed 2026-12-28, as built)
- Compression base: δ_eff uses each lot's own fill-time δ_lot (so targets are continuous at q = 0.50 and equal the baseline target there). With δ_base ≥ 0.022 and q ≤ 1, δ_eff ≥ 0.022 × 0.60 = 0.0132, so the 1.0% floor cannot bind with the manual constants; the floor is tested on the pure function.
- Skewed buys keep the USDT budget u_m (Q re-sized), not the coin quantity.
- P_fill = the actual fill price (rung price for a maker fill, the open for a gap fill).

Confirmation (user, 2026-12-28): (1) per-lot locked δ_base for compression keeps targets continuous at q = 0.50; the 1.32% practical minimum clears the 1.5× round-trip stress fees and the 1.0% floor stays as a formula guard; (2) the fixed USDT budget u_m on widened buys enforces the C_alloc ceiling; (3) the actual fill price (including gap-down opens) is the sell-target base. Moving the unlock check to R3 requirement 6b is also confirmed.
