"""Trend v2 M2 - one coin's holding cycle (spec sections 4-5). FLAT <-> HOLDING across ENTER, TOP_UP, TRIM, FULL_EXIT and stops.
Pure bookkeeping, no I/O. Prices passed in are raw bar prices; slippage s and taker fee f are applied here:
buy P_fill = raw (1 + s), cost = qty P_fill (1 + f); sell P_fill = raw (1 - s), net = qty P_fill (1 - f).
"""
from dataclasses import dataclass
from typing import Optional
import pandas as pd
from . import config as C
@dataclass(frozen=True)
class ClosedCycle:
    symbol: str
    entry_ts: pd.Timestamp
    exit_ts: pd.Timestamp
    total_cost: float
    total_proceeds: float           # all net proceeds of the cycle: TRIMs plus the closing sale
    pi_cycle: float                 # total_proceeds - total_cost
    return_pct: float               # pi_cycle / total_cost
    bars_held: int
    exit_reason: str                # full_exit, gap_stop, intrabar_stop
class Position:
    def __init__(self, symbol: str, f_taker: float, slippage: float):
        self.symbol, self.f, self.s = symbol, f_taker, slippage
        self._reset()
    def _reset(self):
        self.qty = 0.0
        self.entry_ts: Optional[pd.Timestamp] = None
        self.cycle_total_cost = 0.0
        self.cycle_total_proceeds = 0.0
        self.remaining_cost_basis = 0.0
        self.p_peak = 0.0
        self.p_stop = 0.0
        self.bars_held = 0
    @property
    def holding(self) -> bool:
        return self.qty > 0
    def buy_price(self, raw: float) -> float:
        return raw * (1 + self.s)
    def sell_price(self, raw: float) -> float:
        return raw * (1 - self.s)
    def enter(self, ts, raw_open: float, qty: float, atr_signal: float) -> float:
        """Open a cycle at the bar open. Returns the cash cost."""
        if self.holding:
            raise ValueError(f"{self.symbol}: enter while holding")
        if qty <= 0:
            raise ValueError("qty must be positive")
        p_fill = self.buy_price(raw_open)
        cost = qty * p_fill * (1 + self.f)
        self.qty, self.entry_ts = qty, ts
        self.cycle_total_cost = self.remaining_cost_basis = cost
        self.cycle_total_proceeds = 0.0
        self.p_peak = p_fill
        self.p_stop = p_fill - C.ATR_STOP_MULT * atr_signal
        self.bars_held = 1
        return cost
    def top_up(self, raw_open: float, qty: float, atr_signal: float) -> float:
        if not self.holding:
            raise ValueError(f"{self.symbol}: top_up while flat")
        if qty <= 0:
            raise ValueError("qty must be positive")
        p_fill = self.buy_price(raw_open)
        cost = qty * p_fill * (1 + self.f)
        self.qty += qty
        self.cycle_total_cost += cost
        self.remaining_cost_basis += cost
        self.p_peak = max(self.p_peak, p_fill)
        self.p_stop = max(self.p_stop, self.p_peak - C.ATR_STOP_MULT * atr_signal)   # never lowered
        return cost
    def trim(self, raw_open: float, qty: float) -> float:
        """Partial sale 0 < qty < held. Proportional cost basis. Returns net proceeds."""
        if not self.holding or not (0 < qty < self.qty):
            raise ValueError(f"{self.symbol}: trim qty {qty} outside (0, {self.qty})")
        net = qty * self.sell_price(raw_open) * (1 - self.f)
        self.remaining_cost_basis -= self.remaining_cost_basis * (qty / self.qty)
        self.qty -= qty
        self.cycle_total_proceeds += net
        return net
    def close(self, ts, raw_price: float, reason: str):
        """Sell everything. Returns (net_proceeds of this sale, ClosedCycle). The position is FLAT afterwards."""
        if not self.holding:
            raise ValueError(f"{self.symbol}: close while flat")
        net = self.qty * self.sell_price(raw_price) * (1 - self.f)
        total_proceeds = self.cycle_total_proceeds + net
        pi = total_proceeds - self.cycle_total_cost
        cyc = ClosedCycle(self.symbol, self.entry_ts, ts, self.cycle_total_cost, total_proceeds, pi,
                          pi / self.cycle_total_cost, self.bars_held, reason)
        self._reset()
        return net, cyc
    # ---- stop logic -------------------------------------------------------------------------------------------
    def gap_hit(self, open_: float) -> bool:
        return self.holding and open_ <= self.p_stop
    def intrabar_hit(self, low: float) -> bool:
        return self.holding and low <= self.p_stop
    def update_peak(self, high: float) -> None:
        if self.holding:
            self.p_peak = max(self.p_peak, high)
    def ratchet(self, atr_d: float) -> None:
        """23:00 UTC close of a complete day: P_stop = max(P_stop, P_peak - 3 ATR_14d). Never lowers. Skips a non-finite ATR."""
        if self.holding and atr_d == atr_d and atr_d > 0:
            self.p_stop = max(self.p_stop, self.p_peak - C.ATR_STOP_MULT * atr_d)