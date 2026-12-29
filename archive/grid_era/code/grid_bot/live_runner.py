"""
Live runner: drives LiveGridStrategy from Binance kline WebSocket closed candles.

- On start: backfill indicator history from REST (no trading on historical bars).
- Each closed candle: fill any gap via REST (indicators only), then strategy.on_bar(...) on the new bar.
- Reconnects with backoff; SIGTERM/SIGINT (ECS stop) finish the current bar, persist state and exit.
Candle timestamps are the candle OPEN time (same as ccxt fetch_ohlcv and the backtest CSV).
"""
from __future__ import annotations

import asyncio
import json
import os
import signal
import time
from typing import Any, Callable, List, Optional

import ccxt

WS_BASE = {
    "mainnet": "wss://stream.binance.com:9443/ws",
    "testnet": "wss://stream.testnet.binance.vision/ws",
}


def timeframe_ms(timeframe: str) -> int:
    return int(ccxt.Exchange.parse_timeframe(timeframe) * 1000)


def ws_url(symbol: str, timeframe: str, binance_env: str) -> str:
    override = os.getenv("BINANCE_WS_URL")
    stream = f"{symbol.replace('/', '').lower()}@kline_{timeframe}"
    base = override.rstrip("/") if override else WS_BASE[binance_env]
    return f"{base}/{stream}"


def backfill(strategy: Any, exchange: Any, symbol: str, timeframe: str, since_ms: Optional[int] = None, until_ms: Optional[int] = None, bars: int = 250, now_ms: Optional[int] = None) -> Optional[int]:
    """
    Load closed candles from REST into the indicator table (strategy.warmup_bar), no trading.
    `since_ms` / `until_ms` bound the open times (until is exclusive). Returns the last stored open time.
    """
    tf = timeframe_ms(timeframe)
    now_ms = now_ms if now_ms is not None else int(time.time() * 1000)
    if since_ms is None:
        since_ms = now_ms - (bars + 1) * tf
    last: Optional[int] = None
    cursor = since_ms
    while True:
        candles: List[List[float]] = exchange.fetch_ohlcv(symbol, timeframe, since=cursor, limit=1000) or []
        if not candles:
            break
        progressed = False
        for ts, o, h, l, c, v in candles:
            ts = int(ts)
            if ts < since_ms or (until_ms is not None and ts >= until_ms):
                continue
            if ts + tf > now_ms:
                continue  # candle still open
            if last is not None and ts <= last:
                continue
            strategy.warmup_bar(ts, float(o), float(h), float(l), float(c), float(v))
            last = ts
            progressed = True
        next_cursor = int(candles[-1][0]) + tf
        if not progressed or next_cursor <= cursor or (until_ms is not None and next_cursor >= until_ms) or next_cursor + tf > now_ms:
            break
        cursor = next_cursor
    return last


class KlineHandler:
    """Turns kline WebSocket messages into on_bar calls; fills gaps between closed candles."""

    def __init__(self, strategy: Any, timeframe: str, gap_fill: Callable[[int, int], Optional[int]], last_ts: Optional[int] = None, logger: Any = None):
        self.strategy = strategy
        self.tf = timeframe_ms(timeframe)
        self.gap_fill = gap_fill
        self.last_ts = last_ts
        self.logger = logger

    def _log(self, msg: str, level: str = "INFO") -> None:
        if self.logger is not None:
            self.logger.log(msg, level=level)

    def handle(self, message: str) -> bool:
        """Process one WebSocket message. Returns True when a bar was traded."""
        try:
            data = json.loads(message)
        except (TypeError, ValueError):
            return False
        k = data.get("k") or {}
        if not k.get("x"):
            return False  # candle not closed yet
        ts = int(k["t"])
        if self.last_ts is not None and ts <= self.last_ts:
            return False  # duplicate / replay after reconnect

        if self.last_ts is not None and ts - self.last_ts > self.tf:
            missing = (ts - self.last_ts) // self.tf - 1
            self._log(f"[RUNNER] gap of {missing} candle(s) before {ts}; backfilling indicators", level="WARN")
            try:
                self.gap_fill(self.last_ts + self.tf, ts)
            except Exception as e:
                self._log(f"[RUNNER] gap backfill error: {e}", level="ERROR")

        o, h, l, c, v = (float(k[x]) for x in ("o", "h", "l", "c", "v"))
        tbv = float(k["V"]) if k.get("V") is not None else None  # taker buy base volume (order-flow gate)
        self.strategy.on_bar(ts, o, h, l, c, v, taker_buy_volume=tbv)
        self.last_ts = ts
        return True


async def run_live(strategy: Any, exchange: Any, symbol: str, timeframe: str, url: str, stop: Optional[asyncio.Event] = None, connect: Any = None) -> None:
    """Main live loop. `connect` defaults to websockets.connect (injectable for tests)."""
    logger = getattr(strategy, "logger", None)
    stop = stop or asyncio.Event()
    loop = asyncio.get_running_loop()
    if connect is None:
        import websockets

        connect = websockets.connect

    last = await loop.run_in_executor(None, lambda: backfill(strategy, exchange, symbol, timeframe))
    if logger:
        logger.log(f"[RUNNER] backfill done last_ts={last}; connecting {url}", level="INFO")

    handler = KlineHandler(
        strategy,
        timeframe,
        gap_fill=lambda since, until: backfill(strategy, exchange, symbol, timeframe, since_ms=since, until_ms=until),
        last_ts=last,
        logger=logger,
    )

    backoff = 1.0
    while not stop.is_set():
        try:
            async with connect(url, ping_interval=20, ping_timeout=20) as ws:
                backoff = 1.0
                if logger:
                    logger.log(f"[RUNNER] connected {url}", level="INFO")
                while not stop.is_set():
                    recv = asyncio.ensure_future(ws.recv())
                    stopper = asyncio.ensure_future(stop.wait())
                    done, _ = await asyncio.wait({recv, stopper}, return_when=asyncio.FIRST_COMPLETED)
                    if stopper in done:
                        recv.cancel()
                        break
                    stopper.cancel()
                    message = recv.result()
                    # on_bar does blocking REST/DB calls → run off the event loop so pings keep flowing
                    await loop.run_in_executor(None, handler.handle, message)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            if stop.is_set():
                break
            if logger:
                logger.log(f"[RUNNER] websocket error: {e}; reconnect in {backoff:.0f}s", level="ERROR")
            try:
                await asyncio.wait_for(stop.wait(), timeout=backoff)
            except asyncio.TimeoutError:
                pass
            backoff = min(backoff * 2, 60.0)

    strategy._persist_state()
    if logger:
        logger.log("[RUNNER] stopped; state saved", level="INFO")


def install_stop_signals(stop: asyncio.Event) -> None:
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stop.set)
        except (NotImplementedError, RuntimeError):
            pass
