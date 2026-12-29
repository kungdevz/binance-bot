# T1 – Config, daily indicators and CSV guard: requirements
Section T1 of [trend-following-v1](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)
Status: done (2026-12-30). Source: [docs/TREND_FOLLOWING_V1_SPEC.md](../../../../docs/TREND_FOLLOWING_V1_SPEC.md) sections 1, 2, 7.

1. `TrendV1Config` SHALL be a frozen dataclass: `mode` (`single` / `portfolio`), `symbols`, `period` (`standard` / `temporal`), `r_earn` in {0.0, 0.035} (default 0.0 since T4: Binance TH has no Earn), `cost_mult` in {1.0, 1.5}. `capital` and `w_max` follow the mode (10,000 / 0.95 and 40,000 / 0.25) and cannot be overridden.
2. `portfolio` mode SHALL require exactly `BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT`; `single` mode exactly one USDT symbol.
3. `f_taker = 0.001 * cost_mult` and `slippage = 0.0002 * cost_mult`.
4. The config hash SHALL be the SHA-256 of the sorted JSON of the config fields and all locked strategy constants. Equal configs give equal hashes; any field or constant change changes it.
5. Exchange filters SHALL come from the committed Harvester snapshot; `temporal` applies the BNB tick override.
6. `guard_path` / `load_hourly` SHALL refuse every CSV unless a `reports/trend-v1-study/PLAN.md` is given that exists, is tracked in git and has no uncommitted changes. The check runs before the file is opened.
7. `daily_table(df_1h)` SHALL return one row per complete 24-bar UTC day with `H_20d_prev`, `L_10d_prev`, `SMA_120d`, `ER_14d`, `ATR_14d`, `entry_signal`, `eval_time` (d 23:00) and `exec_time` (d+1 00:00), exactly as in spec section 2.
8. Incomplete UTC days SHALL produce no row and no error.
9. No value of day `d` SHALL depend on any bar after `d 23:00` (truncation test).

