from dataclasses import dataclass, field
from typing import Any, Dict


@dataclass
class HedgePosition:
    symbol: str
    side: str  # 'SHORT'
    entry_price: float
    qty: float
    leverage: int
    opened_at: int  # ms
    group_id: str  # grid_group_id ปัจจุบัน
    env: str = "backtest"  # 'backtest' / 'live'
    status: str = "OPEN"  # 'OPEN' / 'CLOSED'

    realized_pnl_usdt: float = 0.0
    fee_open_usdt: float = 0.0
    fee_close_usdt: float = 0.0
    closed_at: int | None = None  # ms

    meta: Dict[str, Any] = field(default_factory=dict)

    # เชื่อมกับ DB / Exchange
    db_id: int | None = None  # primary key hedge_positions
    open_order_id: int | None = None  # Binance futures orderId
    close_order_id: int | None = None
    open_order_row_id: int | None = None  # row ใน futures_orders ถ้ามี
    close_order_row_id: int | None = None
