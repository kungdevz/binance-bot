# backtest_strategy.py
from __future__ import annotations

import os
from typing import Any, Dict, Optional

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
        )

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

        self.logger.log(f"Loading OHLCV data from {file_path}", level="INFO")
        df = pd.read_csv(file_path, parse_dates=["Time"])
        df.rename(columns={"Time": "time", "Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"}, inplace=True)
        df.set_index("time", inplace=True)

        # first `warmup_bars` rows only seed indicators; every later bar sees a rolling
        # window of the previous `history_bars` rows (enough for EMA200 warm-up)
        warmup_bars = 100
        history_bars = int(os.getenv("BACKTEST_HISTORY_BARS", "250"))

        for i in range(warmup_bars, len(df)):
            idx = df.index[i]
            row = df.iloc[i]
            df_history = df.iloc[max(0, i - history_bars) : i]
            ts = int(idx.value // 10**6)  # Timestamp → ms
            self.on_bar(ts, float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"]), float(row["volume"]), df_history)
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
