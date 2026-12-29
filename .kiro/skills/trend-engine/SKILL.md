---
name: trend-engine
description: Coding rules for the spot trend-following engine on Binance TH (grid_bot/core, grid_bot/db/trend_store.py, grid_bot/strategy/trend_v*). Use when writing or changing indicators, sizing, allocation, ledger or persistence code.
---
# Trend engine coding rules

- **Layout.** Shared helpers in `grid_bot/core/` (`filters.py`, `spot_filters.json`, `indicators.py`). Strategies in `grid_bot/strategy/trend_v1/` and `trend_v2/`. Persistence in `grid_bot/db/trend_store.py`. Never import from `archive/`.
- **Timing.** A UTC day counts only with all 24 hourly bars. Daily values are known at the close of the 23:00 UTC bar; actions execute at the next 00:00 UTC open. Weekly decisions use the Sunday 23:00 UTC close and run Monday 00:00 UTC.
- **Money.** Fee 0.10% (`/USDT`) per side times `cost_mult`; slippage 2 bps per side times `cost_mult`; `r_earn = 0.0`. On a buy the fee comes out of the received coin: net quantity = gross x (1 - fee). Sell quantity = `floor(net / stepSize) * stepSize`, and must pass `minQty` and `minNotional`.
- **Config.** Frozen dataclass, SHA-256 hash of its JSON plus the locked constants. A real-CSV loader refuses to open a file unless a tracked, clean `reports/<study>/PLAN.md` exists.
- **Numerics.** Cast numpy floats to `float` before `Decimal` or exchange rounding. `to_numpy` arrays can be read-only: copy before editing. Use `ddof = 1` only where the spec says so.
- **Tests.** One test file per spec section (`tests/test_trend_v2_r01.py`, ...), synthetic data only, including a no-look-ahead test (truncate and perturb the future) and a conservation test. Run as its own command, redirected to a temp log.
- **Persistence.** Parameterized SQL, UTC ISO timestamps through `utc_iso()`, idempotent writes keyed by `client_order_id`, no secrets stored.
- **Safety.** No order, no authenticated call, no push without the user's approval.
