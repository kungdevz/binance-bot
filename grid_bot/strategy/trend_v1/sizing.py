"""Trend v1 T2 – volatility position sizing (spec section 3). Pure functions, no I/O."""
import math
from dataclasses import dataclass
from decimal import Decimal

from . import config as C


def floor_step(qty: float, step: float) -> float:
    """Round qty down to a multiple of step, exactly on the decimal form of the inputs."""
    if not (math.isfinite(qty) and math.isfinite(step)) or step <= 0 or qty <= 0:
        return 0.0
    s = Decimal(str(step))
    return float((Decimal(str(qty)) // s) * s)


@dataclass(frozen=True)
class SizingResult:
    skipped: bool
    reason: str = ""                # "" when filled; else bad_atr, bad_input, below_min_qty, below_min_notional
    qty: float = 0.0
    p_entry: float = 0.0
    delta_stop: float = 0.0         # 3.0 * ATR_14d
    stop_0: float = 0.0             # P_entry - delta_stop
    r_unit: float = 0.0             # 0.01 * E_op_t


def _pos(x) -> bool:
    return isinstance(x, (int, float)) and math.isfinite(x) and x > 0


def _skip(reason: str, **kw) -> SizingResult:
    return SizingResult(skipped=True, reason=reason, **kw)


def size_entry(e_op: float, c_free: float, open_next: float, atr: float, w_max: float, f_taker: float,
               slippage: float, flt, risk_per_trade: float = C.RISK_PER_TRADE) -> SizingResult:
    """Quantity for an entry at Open_{t+1}. `flt` has step, min_qty, min_notional (T1 `Filters`). Never raises on bad data.

    `risk_per_trade` (default 0.01, the locked study value) sets R_unit = risk_per_trade * E_op (paper profiles only).
    """
    if not _pos(atr):
        return _skip("bad_atr")
    if not (_pos(e_op) and _pos(c_free) and _pos(open_next)):
        return _skip("bad_input")
    p_entry = open_next * (1 + slippage)
    delta = C.ATR_STOP_MULT * atr
    r_unit = risk_per_trade * e_op
    q_cap = min(e_op * w_max, c_free) / (p_entry * (1 + f_taker))
    q_risk = r_unit / delta
    qty = floor_step(min(q_cap, q_risk), flt.step)
    info = dict(p_entry=p_entry, delta_stop=delta, stop_0=p_entry - delta, r_unit=r_unit)
    if qty < flt.min_qty or qty <= 0:
        return _skip("below_min_qty", **info)
    if qty * p_entry < flt.min_notional:
        return _skip("below_min_notional", **info)
    return SizingResult(skipped=False, qty=qty, **info)
