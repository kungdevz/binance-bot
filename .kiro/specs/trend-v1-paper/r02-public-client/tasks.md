# R2 – Binance TH public market-data client: tasks
Section R2 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- [x] 2.1 One read-only schema check against `api.binance.th` (time, klines v1 and v3, exchangeInfo), recorded in requirements item 2.
- [x] 2.2 `grid_bot/core/binance_th_public.py`: path allow-list, timeout and retry, kline validation, paging, open-hour exclusion, filters.
- [x] 2.3 Tests `test_r02_*` with a fake HTTP session: pagination over 3 pages, open-hour exclusion, retry then success, 4xx raises, unknown path refused, no key header, bad row refused, filters parse and non-TRADING refused.
