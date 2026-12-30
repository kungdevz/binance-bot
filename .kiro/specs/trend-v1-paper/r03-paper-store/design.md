# R3 – Store schema v2: klines, paper state, nested transactions: design
Section R3 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- `SCHEMA_VERSION = 2`. `SCHEMA` adds `klines_1h` and `paper_state` and the three new `signal_snapshots` columns. `init_schema` runs the script (all `IF NOT EXISTS`), then adds any missing `signal_snapshots` column with `ALTER TABLE ... ADD COLUMN` (a version-1 file), then sets `user_version = 2`.
- `klines_1h (symbol, open_ms INTEGER, open_time_utc, open, high, low, close, volume, close_ms, PRIMARY KEY (symbol, open_ms))`. `upsert_klines(symbol, rows)` uses `INSERT OR IGNORE` (Binance does not revise a closed bar) and returns the number of new rows; `klines(symbol)` returns `(open_ms, open, high, low, close, volume)` tuples sorted; `last_kline_ms(symbol)`.
- `paper_state (strategy_id PRIMARY KEY, profile, mode CHECK = 'PAPER', config_hash, config_json, capital_usdt, symbols_json, filters_json, warmup_start_utc, start_ts_utc, last_ts_utc, n_bars, state_json, created_utc, updated_utc)`. `save_paper_state(strategy_id, **fields)` upserts; `load_paper_state(strategy_id)`; `paper_profiles()`.
- `transaction()`: a context manager with a depth counter. Depth 0: on exit commit, on exception roll back. Nested: no commit. Every method that used `with self.conn:` now uses `with self.transaction():`.
- `tests/test_trend_db.py`: the table list and `user_version` assertions follow the new schema.
