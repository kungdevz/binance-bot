# ------------------------------------------------------------------
# Abstract “I/O” methods – ให้ subclass ไป implement
# ------------------------------------------------------------------
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Union

from grid_bot.datas.position import Position


class IGridIO(ABC):
    """
    Abstract I/O methods for grid bot.
    Subclasses must implement these methods for live or backtest functionality.
    """

    @abstractmethod
    def _io_place_spot_buy(self, timestamp_ms: int, price: float, qty: float, grid_id: str) -> Dict[str, Any]:
        """
        ให้ subclass live/backtest ไป implement:
        - live: เรียก ExchangeSync.market_buy_cost (MARKET, cost = price * qty) + เขียน DB
        - backtest: จำลอง fill ทันที + เขียน DB (ถ้าต้องการ)
        return: order record (spot_orders format) incl. executed_qty / cummulative_quote_qty /
                fee_quote / fee_base; {} when nothing was filled
        """
        raise NotImplementedError

    @abstractmethod
    def _io_place_spot_sell(self, timestamp_ms: int, position: Position, sell_price: float) -> Dict[str, Any]:
        """
        ให้ subclass ไป implement:
        - live: ยิง sell ไปที่ exchange (limit/market แล้วแต่ design)
        - backtest: จำลอง fill ทันที
        """
        raise NotImplementedError

    @abstractmethod
    def _io_open_hedge_short(self, timestamp_ms: int, qty: float, price: float, reason: str) -> Optional[Union[float, Dict[str, float]]]:
        """
        เปิด short futures จริง (live) หรือ mock (backtest)
        return: entry price, or {"price": avg_fill, "qty": filled_qty} when the fill differs; None ถ้า fail
        """
        raise NotImplementedError

    @abstractmethod
    def _io_close_hedge(self, timestamp_ms: int, qty: float, price: float, reason: str) -> Optional[float]:
        """
        ปิด short futures จริง (live) หรือ mock (backtest)
        return: close fill price; None if the close failed (the base class then keeps the hedge)
        """
        raise NotImplementedError

    @abstractmethod
    def _run(self, timestamp_ms: int) -> None:
        """
        main loop I/O operation per timestamp
        """
        raise NotImplementedError

    @abstractmethod
    def _io_refresh_balances(self) -> None:
        """
        ใช้ refresh available_capital (spot) และ futures_available_margin (futures)
        - backtest/forward: จาก DB
        - live: จาก exchange
        """
        raise NotImplementedError
