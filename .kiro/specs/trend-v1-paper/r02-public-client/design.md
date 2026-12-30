# R2 – Binance TH public market-data client: design
Section R2 of [trend-v1-paper](../README.md) · [requirements](requirements.md) · [design](design.md) · [tasks](tasks.md)

- `PublicClient(base_url=BASE_URL, timeout=10.0, retries=3, backoff=1.0, session=None, sleep=time.sleep)`. `session` is any object with `get(url, params=..., timeout=..., headers=...)` returning `status_code` and `json()`; default `requests.Session()`. Tests inject a fake session and a no-op `sleep`.
- `ALLOWED_PATHS = {TIME_PATH, EXCHANGE_INFO_PATH, KLINES_PATH}`; `_get(path, params)` refuses others and sends only `Accept: application/json`. `base_url` must start with `https://`.
- TLS behind a corporate proxy: `requests` honours `REQUESTS_CA_BUNDLE`; the client adds nothing.
- `closed_klines`: `cutoff = floor_hour(now_ms)` (open time of the current, incomplete hour); request `startTime=start, limit=1000`, plus `endTime=cutoff - 1` only when `cutoff - 1 - start <= 7 days` (Binance TH code -4088 otherwise); keep rows with `open_ms >= start`, `close_ms < now_ms`, `open_ms < floor_hour(now_ms)`; next page `start = last_open + 3,600,000`; stop on a short or empty page; cap 10,000 pages.
- `Kline` is a frozen dataclass `(open_ms, open, high, low, close, volume, close_ms)`.
- `filters(symbols)` uses `grid_bot.core.filters.parse_exchange_info` (MIN_NOTIONAL fallback already there) and checks `status == "TRADING"`.
