# R3 – Store schema v2: klines, paper state, nested transactions: requirements
Section R3 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. `TrendStore` SHALL move to schema version 2 and upgrade a version-1 file in place without data loss; a newer version is still refused.
2. New table `klines_1h` SHALL keep closed public 1h bars, primary key (`symbol`, `open_ms`); a repeated insert of the same bar is a no-op.
3. New table `paper_state` SHALL keep one row per `strategy_id`: profile, mode (`PAPER` only), config hash and JSON, capital, symbols, exchange filters, warm-up start, first and last processed bar, bar count, engine state JSON, created and updated time.
4. `signal_snapshots` SHALL gain nullable columns `channel_high` (H_20d_prev), `channel_low` (L_10d_prev) and `efficiency_ratio` (ER_14d); `record_signal` takes them as optional keywords.
5. `TrendStore.transaction()` SHALL group writes: all writes inside commit together or roll back together; the existing write methods join an open transaction instead of committing on their own. Behaviour outside a transaction is unchanged.
6. Standard library only, parameterized SQL, timestamps via `utc_iso()`.
