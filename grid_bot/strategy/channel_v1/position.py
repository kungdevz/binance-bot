"""channel_v1 R2 - one-symbol position with dual targets, breakeven ratchet and forced exits (spec 4.2-4.4, D9-D19). No I/O.
The position holds `qty` coins (net of the base-coin buy fee). Exit quantities are floored to stepSize; the remainder of a
final exit is returned as `dust_out` and carried by the session per symbol (`dust_in` is sold with the final exit).
"""
from dataclasses import dataclass, field
from typing import List, Optional
from grid_bot.strategy.trend_v1.sizing import floor_step
from . import config as C
from .sizing import SizingResult

GAP_STOP, INTRABAR_STOP, TP1, TP2, TP1_FULL = "gap_stop", "intrabar_stop", "tp1", "tp2", "tp1_full"
TIME_STOP, MACRO, PREEMPT = "time_stop", "macro_breakdown", "trend_preempt_handoff"


@dataclass
class Leg:
    time: object
    reason: str
    qty: float
    price: float
    gross: float
    fee: float
    net: float


@dataclass(frozen=True)
class ClosedTrade:
    entry_time: object
    exit_time: object
    p_entry: float
    q_gross: float
    q_net: float
    total_entry_cost: float
    r_unit: float
    stop_0: float
    stop_at_exit: float
    legs: tuple
    net_proceeds: float
    pi_net: float
    r_multiple: float
    gross_return: float
    bars_held: int
    exit_reason: str
    dust_out: float


class ChannelPosition:
    def __init__(self, f_taker: float, slippage: float, flt, cfg: C.ChannelV1Config):
        self.f, self.s, self.flt, self.cfg = f_taker, slippage, flt, cfg
        self.open = False

    # ---- entry -------------------------------------------------------------------------------------------------
    def fill(self, time, sz: SizingResult) -> None:
        if self.open:
            raise ValueError("already open")
        if sz.skipped:
            raise ValueError(f"cannot enter on a skipped sizing ({sz.reason})")
        self.open, self.entry_time = True, time
        self.p_entry, self.q_gross, self.q_net, self.qty = sz.p_entry, sz.q_gross, sz.q_net, sz.q_net
        self.r_unit, self.stop_0, self.p_stop = sz.r_unit, sz.stop_0, sz.stop_0
        self.tp1, self.tp2, self.atr = sz.tp1, sz.tp2, sz.atr
        self.total_entry_cost = sz.q_gross * sz.p_entry
        self.tp1_done = False
        self.bars_held = 1
        self.legs: List[Leg] = []

    # ---- exits -------------------------------------------------------------------------------------------------
    def _sell(self, time, qty: float, price: float, reason: str) -> Leg:
        gross = qty * price
        leg = Leg(time, reason, qty, price, gross, gross * self.f, gross * (1 - self.f))
        self.legs.append(leg)
        self.qty -= qty
        return leg

    def _final(self, time, price: float, reason: str, dust_in: float) -> ClosedTrade:
        """Sell everything sellable (floored) at `price`; the rest becomes dust."""
        avail = self.qty + dust_in
        q = floor_step(avail, self.flt.step)
        if q > 0:
            self._sell(time, q, price, reason)
        else:
            self.legs.append(Leg(time, reason, 0.0, price, 0.0, 0.0, 0.0))
        dust_out = avail - q
        self.qty = 0.0
        net = sum(l.net for l in self.legs)
        sold = sum(l.qty for l in self.legs)
        pi = net - self.total_entry_cost
        gr = (sum(l.qty * l.price for l in self.legs) / sold) / self.p_entry - 1.0 if sold > 0 else -1.0
        t = ClosedTrade(self.entry_time, time, self.p_entry, self.q_gross, self.q_net, self.total_entry_cost, self.r_unit,
                        self.stop_0, self.p_stop, tuple(self.legs), net, pi, pi / self.r_unit, gr, self.bars_held, reason,
                        dust_out)
        self.open = False
        return t

    def gap_check(self, time, open_: float, dust_in: float = 0.0) -> Optional[ClosedTrade]:
        """Count the bar; exit at Open*(1-s) when Open <= P_stop."""
        if not self.open:
            return None
        self.bars_held += 1
        if open_ <= self.p_stop:
            return self._final(time, open_ * (1 - self.s), GAP_STOP, dust_in)
        return None

    def forced_exit(self, time, open_: float, reason: str, dust_in: float = 0.0) -> ClosedTrade:
        return self._final(time, open_ * (1 - self.s), reason, dust_in)

    def intrabar(self, time, open_: float, high: float, low: float, dust_in: float = 0.0) -> List:
        """Stop first (worst case), then TP1, TP2, then the ratchet. Returns [] or [ClosedTrade] (partial legs stay inside)."""
        if not self.open:
            return []
        if low <= self.p_stop:
            return [self._final(time, self.p_stop * (1 - self.s), INTRABAR_STOP, dust_in)]
        if not self.tp1_done and high >= self.tp1:
            px = max(open_, self.tp1) * (1 - self.s)
            half = floor_step(0.5 * self.q_net, self.flt.step)
            rem = self.qty - half
            if half <= 0 or rem < self.flt.min_qty or rem * self.tp1 < self.flt.min_notional:
                return [self._final(time, px, TP1_FULL, dust_in)]
            self._sell(time, half, px, TP1)
            self.tp1_done = True
        if self.tp1_done and high >= self.tp2:
            return [self._final(time, max(open_, self.tp2) * (1 - self.s), TP2, dust_in)]
        if self.tp1_done or high >= self.p_entry + self.atr:      # ratchet applies from the next bar (D14)
            self.p_stop = max(self.p_stop, self.p_entry * C.BREAKEVEN_MULT)
        return []
