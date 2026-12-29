# backtest_strategy.py
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from grid_bot.database.logger import Logger
from .base_strategy import BaseGridStrategy, Position


class BacktestGridStrategy(BaseGridStrategy):
    """
    Strategy สำหรับ backtest / forward_test
    - ไม่ยิงคำสั่งไป exchange จริง
    - จำลอง fill ทันที
    - DB ใช้เป็น log / record เท่านั้น
    """

    def __init__(
        self,
        symbol: str,
        symbol_future: str,
        initial_capital: float,
        grid_levels: int,
        atr_multiplier: float,
        reserve_ratio: float,
        logger: Optional[Logger] = None,
        order_size_usdt: float = 0.0,
        recenter_mode: str = "liquidate",
        futures_file: Optional[str] = None,
        funding_file: Optional[str] = None,
        of_gate: str = "off",
        hedge_enabled: bool = True,
        spacing_mode: str = "atr",
        tp_spacings: float = 1.0,
    ) -> None:
        super().__init__(
            symbol=symbol,
            symbol_future=symbol_future,
            initial_capital=initial_capital,
            grid_levels=grid_levels,
            atr_multiplier=atr_multiplier,
            reserve_ratio=reserve_ratio,
            mode="backtest",
            logger=logger,
            order_size_usdt=order_size_usdt,
            recenter_mode=recenter_mode,
            of_gate=of_gate,
            hedge_enabled=hedge_enabled,
            spacing_mode=spacing_mode,
            tp_spacings=tp_spacings,
        )
        # optional USDT-M perpetual data: hedge prices from the perp close, funding every 8h
        self.futures_file = futures_file
        self.funding_file = funding_file
        self._fut_close: Dict[int, float] = {}
        self._funding: List[Tuple[int, float]] = []
        self._funding_idx = 0
        self._bar_ts: Optional[int] = None
        self.funding_pnl = 0.0
        self.funding_events = 0

        self.logger.log("[BacktestGridStrategy] initialized", level="INFO")

    # ------------------------------------------------------------------
    # implement abstract I/O
    # ------------------------------------------------------------------
    def _io_place_spot_sell(self, timestamp_ms: int, position: Position, sell_price: float) -> Dict[str, Any]:
        """
        จำลอง SELL สำหรับ backtest
        - fill ทันที
        - ฟอร์แมต field ให้เหมือน live (_build_spot_order_data)
        """
        resp = self.util._mock_spot_order(
            symbol=position.symbol,
            side="SELL",
            price=sell_price,
            qty=position.qty,
            timestamp_ms=timestamp_ms,
            grid_id=position.group_id,
        )
        data = self.util._build_spot_order_data(resp, grid_id=position.group_id)

        try:
            self.spot_orders_db.create_order(data)
        except Exception as e:
            self.logger.log(f"[Backtest] create_order SELL error: {e}", level="ERROR")

        return data

    def _io_place_spot_buy(self, timestamp_ms: int, price: float, qty: float, grid_id: str) -> Dict[str, Any]:
        """
        จำลองว่า order ถูก fill ทันที (BACKTEST)
        เขียนลง SpotOrders DB ในรูปแบบ field เดียวกับ live (_build_spot_order_data)
        """
        resp = self.util._mock_spot_order(symbol=self.symbol, side="BUY", price=price, qty=qty, timestamp_ms=timestamp_ms, grid_id=grid_id)
        data = self.util._build_spot_order_data(resp, grid_id=grid_id)

        try:
            self.spot_orders_db.create_order(data)
        except Exception as e:
            self.logger.log(f"[Backtest] create_order BUY error: {e}", level="ERROR")

        return data

    def _run(self, file_path: Optional[str] = None) -> None:
        """
        Execute a backtest over a CSV OHLCV file.
        If file_path is None, fall back to env OHLCV_FILE.
        """
        file_path = file_path or os.getenv("OHLCV_FILE")
        if not file_path or not os.path.exists(file_path):
            raise ValueError("OHLCV_FILE must be set in env or config for backtest and point to an existing file")

        self._reset_backtest_tables()
        self._load_futures_data()

        self.logger.log(f"Loading OHLCV data from {file_path}", level="INFO")
        df = pd.read_csv(file_path, parse_dates=["Time"])
        df.rename(columns={"Time": "time", "Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"}, inplace=True)
        df.set_index("time", inplace=True)

        # first `warmup_bars` rows only seed indicators; every later bar sees a rolling
        # window of the previous `history_bars` rows (enough for EMA200 warm-up)
        warmup_bars = int(os.getenv("BACKTEST_WARMUP_BARS", "100"))
        history_bars = int(os.getenv("BACKTEST_HISTORY_BARS", "250"))
        has_taker = "TakerBuyVolume" in df.columns
        fp_cols = [c for c in df.columns if c.startswith("fp_")]  # tick footprint features (grid_bot/tools/footprint.py)

        # warm-up rows only feed the order-flow gate (indicators come from the rolling history window)
        of = getattr(self, "_of", None)
        if of is not None:
            for j in range(min(warmup_bars, len(df))):
                w = df.iloc[j]
                of.update(float(w["high"]), float(w["low"]), float(w["volume"]), float(w["TakerBuyVolume"]) if has_taker else None)

        for i in range(warmup_bars, len(df)):
            idx = df.index[i]
            row = df.iloc[i]
            df_history = df.iloc[max(0, i - history_bars) : i]
            ts = int(idx.value // 10**6)  # Timestamp → ms
            tbv = float(row["TakerBuyVolume"]) if has_taker else None
            feats = {c: row[c] for c in fp_cols} if fp_cols else None
            self.on_bar(ts, float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"]), float(row["volume"]), df_history, taker_buy_volume=tbv, bar_features=feats)
        return None

    def _io_open_hedge_short(self, timestamp_ms: int, qty: float, price: float, reason: str) -> Optional[float]:
        """
        เปิด short futures จริง (live) หรือ mock (backtest)
        return: entry_price ถ้าสำเร็จ, None ถ้า fail
        """
        self.logger.log(f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [HEDGE_IO] open short backtest_strategy qty={qty:.4f} @ {price:.4f}, reason={reason}", level="INFO")
        try:
            # short open = SELL; persistence is done once in BaseGridStrategy._record_hedge_open
            resp = self.util._mock_futures_order(self.symbol_future, "SELL", price, qty, leverage=self.hedge_leverage)
            return float(resp.get("info", {}).get("price", price))
        except Exception as e:
            self.logger.log(f"[BACKTEST] open hedge error: {e}", level="ERROR")
            return None

    def _io_close_hedge(self, timestamp_ms: int, qty: float, price: float, reason: str) -> Optional[float]:
        """
        จำลองปิด short futures (BACKTEST). Persistence is done in BaseGridStrategy._record_hedge_close.
        return: close price, None on failure
        """
        self.logger.log(
            f"Date: {self.util.timemstamp_ms_to_date(timestamp_ms)} - [HEDGE_IO] close backtest_strategy qty={qty:.4f} @ {price:.4f}, reason={reason}",
            level="INFO",
        )
        try:
            # short close = reduce-only BUY
            resp = self.util._mock_futures_order(self.symbol_future, "BUY", price, qty, leverage=self.hedge_leverage)
            return float(resp.get("info", {}).get("price", price))
        except Exception as e:
            self.logger.log(f"[BACKTEST] close hedge error: {e}", level="ERROR")
            return None

    # ------------------------------------------------------------------
    # futures data (perp prices + funding)
    # ------------------------------------------------------------------
    @staticmethod
    def _to_ms(series: pd.Series) -> List[int]:
        if pd.api.types.is_numeric_dtype(series):
            return [int(x) for x in series]
        return [int(t.value // 10**6) for t in pd.to_datetime(series)]

    def _load_futures_data(self) -> None:
        fut = getattr(self, "futures_file", None) or os.getenv("FUTURES_OHLCV_FILE")
        fnd = getattr(self, "funding_file", None) or os.getenv("FUNDING_FILE")
        self._fut_close, self._funding, self._funding_idx = {}, [], 0
        self.funding_pnl, self.funding_events = 0.0, 0
        if fut:
            f = pd.read_csv(fut)
            self._fut_close = dict(zip(self._to_ms(f["Time"]), f["Close"].astype(float)))
            self.logger.log(f"[Backtest] futures prices loaded: {len(self._fut_close)} rows from {fut}", level="INFO")
        if fnd:
            f = pd.read_csv(fnd)
            self._funding = sorted(zip(self._to_ms(f["Time"]), f["Rate"].astype(float)))
            self._funding_idx = 0
            self.logger.log(f"[Backtest] funding rates loaded: {len(self._funding)} rows from {fnd}", level="INFO")

    def _hedge_price(self, spot_price: float) -> float:
        """Perp close of the current bar when futures data is loaded; spot price otherwise (or on gaps)."""
        fut_close = getattr(self, "_fut_close", None)
        bar_ts = getattr(self, "_bar_ts", None)
        if fut_close and bar_ts is not None:
            return float(fut_close.get(bar_ts, spot_price))
        return float(spot_price)

    def _apply_funding(self, bar_ts: int, spot_close: float) -> None:
        """
        Settle funding events stamped at or before this bar's OPEN time, before the bar trades. The hedge at that
        moment is the state left by the previous bar, i.e. the position held at the funding timestamp.
        A short RECEIVES qty * mark * rate when rate > 0 and PAYS when rate < 0; settled in the futures wallet.
        """
        while self._funding_idx < len(self._funding) and self._funding[self._funding_idx][0] <= bar_ts:
            ts, rate = self._funding[self._funding_idx]
            self._funding_idx += 1
            if not self.hedge_position:
                continue
            mark = self._hedge_price(spot_close)
            payment = float(self.hedge_position["qty"]) * mark * rate
            self.futures_available_margin += payment
            self.funding_pnl += payment
            self.funding_events += 1

    def on_bar(self, timestamp_ms: int, open_price: float, high: float, low: float, close: float, volume: float, hist_df=None, taker_buy_volume: Optional[float] = None, bar_features: Optional[dict] = None) -> None:
        self._bar_ts = int(timestamp_ms)
        if getattr(self, "_funding", None):
            self._apply_funding(int(timestamp_ms), float(close))
        super().on_bar(timestamp_ms, open_price, high, low, close, volume, hist_df, taker_buy_volume, bar_features)

    def _io_refresh_balances(self) -> None:
        # backtest/forward: in-memory capital is the source of truth.
        # Reading DB snapshots here could pick up rows from live or earlier runs.
        return None

    def _reset_backtest_tables(self) -> None:
        """
        Clear this run's tables before a backtest so old grids/positions/candles are not reloaded.
        Only runs when BACKTEST_RESET is true (default) and the table prefix starts with 'backtest'.
        """
        if os.getenv("BACKTEST_RESET", "true").lower() not in ("1", "true", "yes"):
            return
        repos = [self.grid_db, self.ohlcv_db, self.spot_orders_db, self.futures_db, self.acc_balance_db]
        for repo in repos:
            prefix = getattr(repo, "table_prefix", "")
            if not str(prefix).startswith("backtest"):
                self.logger.log(f"[Backtest] skip reset of {getattr(repo, 'table_name', repo)}: prefix '{prefix}' is not a backtest prefix", level="WARN")
                continue
            try:
                n = repo.delete_all_items()
                self.logger.log(f"[Backtest] reset {repo.table_name}: deleted {n} items", level="INFO")
            except Exception as e:
                self.logger.log(f"[Backtest] reset {getattr(repo, 'table_name', repo)} error: {e}", level="ERROR")
