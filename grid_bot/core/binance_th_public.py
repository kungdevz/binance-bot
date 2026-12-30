"""Read-only client for the public market-data REST endpoints of Binance TH (`https://api.binance.th`).

Spec: `.kiro/specs/trend-v1-paper/r02-public-client/`. Only three unauthenticated GET paths are allowed (`/api/v1/time`,
`/api/v1/exchangeInfo`, `/api/v1/klines`); any other path is refused before a request is sent. No API key, no signature, no order
or account endpoint. Schema checked against the live API on 2026-12-30: `/api/v1/klines` returns 12-field arrays (prices as
strings, max `limit=1000`); `/api/v3/klines` is 404 on Binance TH; exchangeInfo uses `MIN_NOTIONAL`. Binance TH refuses
`endTime - startTime` above 7 days (code -4088, HTTP 400), so `endTime` is sent only for windows of at most 7 days.

Behind a TLS-inspecting proxy set `REQUESTS_CA_BUNDLE` to a CA bundle; `requests` reads it.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional

from grid_bot.core import filters as _filters

BASE_URL = "https://api.binance.th"
TIME_PATH = "/api/v1/time"
EXCHANGE_INFO_PATH = "/api/v1/exchangeInfo"
KLINES_PATH = "/api/v1/klines"
ALLOWED_PATHS = frozenset({TIME_PATH, EXCHANGE_INFO_PATH, KLINES_PATH})
HOUR_MS = 3_600_000
MAX_LIMIT = 1000
MAX_PAGES = 10_000
MAX_WINDOW_MS = 7 * 24 * HOUR_MS              # Binance TH: "Maximum time interval is 7 days." (-4088)
RETRY_STATUS = frozenset({429, 500, 502, 503, 504})


class PublicApiError(RuntimeError):
    """HTTP error, refused request or a response that does not match the expected schema."""


@dataclass(frozen=True)
class Kline:
    open_ms: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    close_ms: int


def floor_hour(ms: int) -> int:
    return (int(ms) // HOUR_MS) * HOUR_MS


def parse_kline(row) -> Kline:
    """Validate one `/api/v1/klines` row and convert it. Raises PublicApiError on any schema violation."""
    if not isinstance(row, (list, tuple)) or len(row) != 12:
        raise PublicApiError(f"kline row must have 12 fields: {row!r}")
    try:
        k = Kline(int(row[0]), float(row[1]), float(row[2]), float(row[3]), float(row[4]), float(row[5]), int(row[6]))
    except (TypeError, ValueError) as e:
        raise PublicApiError(f"bad kline row {row!r}: {e}") from None
    prices = (k.open, k.high, k.low, k.close)
    if k.open_ms % HOUR_MS or k.close_ms != k.open_ms + HOUR_MS - 1:
        raise PublicApiError(f"not a 1h bar: open {k.open_ms} close {k.close_ms}")
    if not all(math.isfinite(p) and p > 0 for p in prices) or not (math.isfinite(k.volume) and k.volume >= 0):
        raise PublicApiError(f"bad price or volume: {row!r}")
    if not (k.low <= min(k.open, k.close) and max(k.open, k.close) <= k.high):
        raise PublicApiError(f"inconsistent OHLC: {row!r}")
    return k


class PublicClient:
    def __init__(self, base_url: str = BASE_URL, timeout: float = 10.0, retries: int = 3, backoff: float = 1.0,
                 session=None, sleep=time.sleep):
        if not str(base_url).startswith("https://"):
            raise ValueError("base_url must be https")
        self.base_url = base_url.rstrip("/")
        self.timeout, self.retries, self.backoff, self.sleep = float(timeout), int(retries), float(backoff), sleep
        if session is None:
            import requests
            session = requests.Session()
        self.session = session

    # ---- transport -------------------------------------------------------------------------------------------------
    def _get(self, path: str, params: Optional[dict] = None):
        if path not in ALLOWED_PATHS:
            raise PublicApiError(f"path not allowed (public read-only client): {path}")
        url = self.base_url + path
        last = None
        for attempt in range(self.retries + 1):
            try:
                r = self.session.get(url, params=params or {}, timeout=self.timeout, headers={"Accept": "application/json"})
            except Exception as e:                       # connection error, timeout (requests.RequestException and friends)
                last = f"{type(e).__name__}: {e}"
            else:
                if r.status_code == 200:
                    try:
                        return r.json()
                    except ValueError as e:
                        raise PublicApiError(f"{path}: response is not JSON: {e}") from None
                if r.status_code not in RETRY_STATUS:
                    raise PublicApiError(f"{path}: HTTP {r.status_code}")
                last = f"HTTP {r.status_code}"
            if attempt < self.retries:
                self.sleep(self.backoff * (2 ** attempt))
        raise PublicApiError(f"{path}: failed after {self.retries + 1} attempts ({last})")

    # ---- endpoints -------------------------------------------------------------------------------------------------
    def server_time_ms(self) -> int:
        d = self._get(TIME_PATH)
        if not isinstance(d, dict) or not isinstance(d.get("serverTime"), int):
            raise PublicApiError(f"bad time response: {d!r}")
        return d["serverTime"]

    def exchange_info(self) -> dict:
        d = self._get(EXCHANGE_INFO_PATH)
        if not isinstance(d, dict) or not isinstance(d.get("symbols"), list):
            raise PublicApiError("bad exchangeInfo response")
        return d

    def filters(self, symbols: Iterable[str]) -> Dict[str, _filters.Filters]:
        syms = list(symbols)
        try:
            parsed = _filters.parse_exchange_info(self.exchange_info(), syms)
        except (KeyError, ValueError) as e:
            raise PublicApiError(f"exchangeInfo: {e}") from None
        bad = [s for s in syms if parsed[s]["status"] != "TRADING"]
        if bad:
            raise PublicApiError(f"symbols not TRADING: {bad}")
        return {s: _filters.Filters(parsed[s]["stepSize"], parsed[s]["minQty"], parsed[s]["tickSize"], parsed[s]["minNotional"])
                for s in syms}

    def closed_klines(self, symbol: str, start_ms: int, now_ms: Optional[int] = None, interval: str = "1h") -> List[Kline]:
        """Completed 1h bars with open_ms >= start_ms. The current hour (open_ms >= floor_hour(now)) or any bar with
        close_ms >= now is never returned. `now_ms` defaults to the server time."""
        if interval != "1h":
            raise ValueError("only 1h klines are supported")
        now = self.server_time_ms() if now_ms is None else int(now_ms)
        cutoff = floor_hour(now)
        out: Dict[int, Kline] = {}
        start = int(start_ms)
        for _ in range(MAX_PAGES):
            if start >= cutoff:
                break
            params = {"symbol": symbol, "interval": interval, "startTime": start, "limit": MAX_LIMIT}
            if cutoff - 1 - start <= MAX_WINDOW_MS:       # longer windows page by startTime only; the open hour is filtered below
                params["endTime"] = cutoff - 1
            rows = self._get(KLINES_PATH, params)
            if not isinstance(rows, list):
                raise PublicApiError(f"bad klines response for {symbol}")
            if not rows:
                break
            batch = [parse_kline(r) for r in rows]
            for k in batch:
                if k.open_ms >= start and k.open_ms < cutoff and k.close_ms < now:
                    out[k.open_ms] = k
            last_open = max(k.open_ms for k in batch)
            if len(rows) < MAX_LIMIT or last_open + HOUR_MS <= start:
                break
            start = last_open + HOUR_MS
        else:
            raise PublicApiError(f"{symbol}: more than {MAX_PAGES} pages")
        return [out[t] for t in sorted(out)]
