"""Trend v1 T2 – FLAT_EARN <-> LONG_TREND lifecycle with the asymmetric trailing stop (spec section 4). No I/O."""
import math
from dataclasses import dataclass
from typing import Mapping, Optional

from . import config as C
from .sizing import SizingResult

FLAT_EARN = "FLAT_EARN"
LONG_TREND = "LONG_TREND"
GAP_STOP = "gap_stop"
INTRABAR_STOP = "intrabar_stop"


@dataclass(frozen=True)
class ClosedTrade:
    entry_time: object
    exit_time: object
    p_entry: float
    qty: float
    entry_notional: float
    entry_fee: float
    total_entry_cost: float
    r_unit: float
    stop_0: float
    stop_at_exit: float
    p_peak: float
    exit_price: float
    gross_proceeds: float
    exit_fee: float
    net_proceeds: float
    pi_net: float
    r_multiple: float
    bars_held: int
    exit_reason: str


class Position:
    """One symbol, one position at a time. Fees and slippage come from the run config."""

    def __init__(self, f_taker: float, slippage: float):
        self.f_taker, self.slippage = f_taker, slippage
        self.state = FLAT_EARN
        self._reset()

    def _reset(self):
        self.entry_time = None
        self.p_entry = self.qty = self.entry_notional = self.entry_fee = self.total_entry_cost = 0.0
        self.r_unit = self.stop_0 = self.p_stop = self.p_peak = 0.0
        self.bars_held = 0

    # ---- entry at the 00:00 UTC open ---------------------------------------------------------------------------
    def enter(self, time, open_: float, high: float, low: float, sizing: SizingResult) -> Optional[ClosedTrade]:
        """Fill at sizing.p_entry (Open_t * (1 + s)), then test the entry bar. Returns a trade if the bar stops it out."""
        if self.state == LONG_TREND:
            raise ValueError("already LONG_TREND")
        if sizing.skipped or sizing.qty <= 0:
            raise ValueError(f"cannot enter on a skipped sizing ({sizing.reason})")
        self.state = LONG_TREND
        self.entry_time = time
        self.p_entry, self.qty, self.r_unit = sizing.p_entry, sizing.qty, sizing.r_unit
        self.entry_notional = self.qty * self.p_entry
        self.entry_fee = self.entry_notional * self.f_taker
        self.total_entry_cost = self.entry_notional + self.entry_fee
        self.stop_0 = self.p_stop = sizing.stop_0
        self.p_peak = self.p_entry
        self.bars_held = 1
        if low <= self.p_stop:                                   # no gap test: the fill is the open itself
            return self._close(time, self.p_stop * (1 - self.slippage), INTRABAR_STOP)
        self.p_peak = max(self.p_entry, high)
        return None

    # ---- hourly bars while long --------------------------------------------------------------------------------
    def on_bar(self, time, open_: float, high: float, low: float, close: float,
               daily: Optional[Mapping] = None) -> Optional[ClosedTrade]:
        """Stop test, then peak update, then (if `daily` is given and the position survived) the 23:00 ratchet.

        `daily` carries atr_14d and l_10d_prev of the complete UTC day that closes with this 23:00 bar.
        """
        if self.state != LONG_TREND:
            return None
        self.bars_held += 1
        if open_ <= self.p_stop:
            return self._close(time, open_ * (1 - self.slippage), GAP_STOP)
        if low <= self.p_stop:
            return self._close(time, self.p_stop * (1 - self.slippage), INTRABAR_STOP)
        self.p_peak = max(self.p_peak, high)
        if daily is not None:
            self.ratchet(daily["atr_14d"], daily["l_10d_prev"])
        return None

    def ratchet(self, atr_14d: float, l_10d_prev: float) -> float:
        """P_stop = max(P_stop, P_peak - 3 ATR, L_10d_prev). NaN candidates are ignored; the stop never decreases."""
        cands = [self.p_stop]
        if atr_14d is not None and math.isfinite(atr_14d):
            cands.append(self.p_peak - C.ATR_STOP_MULT * atr_14d)
        if l_10d_prev is not None and math.isfinite(l_10d_prev):
            cands.append(l_10d_prev)
        self.p_stop = max(cands)
        return self.p_stop

    # ---- close -------------------------------------------------------------------------------------------------
    def _close(self, time, exit_price: float, reason: str) -> ClosedTrade:
        gross = self.qty * exit_price
        fee = gross * self.f_taker
        net = gross - fee
        pi = net - self.total_entry_cost
        t = ClosedTrade(entry_time=self.entry_time, exit_time=time, p_entry=self.p_entry, qty=self.qty,
                        entry_notional=self.entry_notional, entry_fee=self.entry_fee,
                        total_entry_cost=self.total_entry_cost, r_unit=self.r_unit, stop_0=self.stop_0,
                        stop_at_exit=self.p_stop, p_peak=self.p_peak, exit_price=exit_price, gross_proceeds=gross,
                        exit_fee=fee, net_proceeds=net, pi_net=pi, r_multiple=pi / self.r_unit,
                        bars_held=self.bars_held, exit_reason=reason)
        self.state = FLAT_EARN
        self._reset()
        return t
