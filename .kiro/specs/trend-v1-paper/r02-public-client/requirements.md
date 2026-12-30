# R2 – Binance TH public market-data client: requirements
Section R2 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

1. `grid_bot/core/binance_th_public.py` SHALL call only `GET https://api.binance.th` paths `/api/v1/time`, `/api/v1/exchangeInfo`, `/api/v1/klines`. Any other path raises before a request is sent. No API key header, no signature, no POST.
2. Schema (checked once against the live public API on 2026-12-30): `/api/v1/klines` returns arrays of 12 fields `[open_ms, open, high, low, close, volume, close_ms, quote_volume, trades, taker_buy_base, taker_buy_quote, ignore]` with prices as strings, max `limit=1000`, first bar `open_ms >= startTime`; `/api/v3/klines` is 404 on Binance TH. `/api/v1/exchangeInfo` has `symbols[].filters` with `LOT_SIZE`, `PRICE_FILTER`, `MIN_NOTIONAL` (no `NOTIONAL`); `/api/v1/time` returns `{"serverTime": ms}`.
3. Each request SHALL use a timeout (default 10 s) and retry connection errors, timeouts, HTTP 429 and 5xx up to 3 times with backoff; other 4xx raise at once.
4. `closed_klines(symbol, start_ms, now_ms)` SHALL page through `startTime` until the end and return only completed 1h bars: a bar is dropped if `close_ms >= now_ms` or `open_ms >= floor_hour(now_ms)`. `now_ms` defaults to the server time.
5. Every kline row SHALL be validated (12 fields, `open_ms` on the hour, `close_ms = open_ms + 3,600,000 − 1`, positive prices, `low <= open, close <= high`); a bad row raises. Output is sorted by `open_ms` without duplicates.
6. `filters(symbols)` SHALL return `grid_bot.core.filters.Filters` per symbol from live `exchangeInfo` and refuse a symbol whose status is not `TRADING`.
