"""Regime v3.0 R2 – asymmetric inventory skew (manual §3.3, D2). Pure functions, re-applied from unskewed values at each close.

q_t = Cost_held / C_alloc in [0, 1]. Only when q_t > 0.50:
- unfilled downside buys: P_skewed = floor(P_m (1 - 0.25 max(0, q - 0.50) ATR_1d / P_0) / tick) x tick, strictly decreasing;
- held downside lots: delta_eff = max(0.010, delta_lot (1 - 0.80 max(0, q - 0.50))), P_sell = ceil(P_fill (1 + delta_eff) / tick) x tick.
The 3 upside base lots are exempt (static targets).
"""
from typing import List, Sequence

from grid_bot.strategy.pyramid.grid_math import ceil_to, floor_to

from . import config as C


def q_ratio(cost_held: float, alloc: float) -> float:
    if alloc <= 0:
        raise ValueError("C_alloc must be > 0")
    return min(1.0, max(0.0, cost_held / alloc))


def skew_active(q: float) -> bool:
    return q > C.Q_SKEW


def excess(q: float) -> float:
    return max(0.0, q - C.Q_SKEW)


def buy_factor(q: float, atr_1d: float, p0: float) -> float:
    return 1 - C.GAMMA_BUY * excess(q) * atr_1d / p0


def skewed_buy_prices(prices: Sequence[float], q: float, atr_1d: float, p0: float, tick: float) -> List[float]:
    """Unskewed rung prices (strictly decreasing) -> quoted prices; unchanged when q <= 0.50. Ordering kept strictly decreasing."""
    if not skew_active(q):
        return list(prices)
    f = buy_factor(q, atr_1d, p0)
    out: List[float] = []
    for p in prices:
        x = floor_to(p * f, tick)
        if out and x >= out[-1]:
            x = floor_to(out[-1] - tick, tick)
        if x <= 0:
            raise ValueError("skewed buy price reached zero")
        out.append(x)
    return out


def delta_eff(delta_lot: float, q: float) -> float:
    if not skew_active(q):
        return delta_lot
    return max(C.DELTA_FLOOR, delta_lot * (1 - C.SELL_COMPRESS * excess(q)))


def sell_target(p_fill: float, delta_lot: float, q: float, tick: float, exempt: bool = False) -> float:
    """LIFO sell price of a held lot. Upside base lots pass exempt=True and keep their static price elsewhere (D2)."""
    d = delta_lot if exempt else delta_eff(delta_lot, q)
    return ceil_to(p_fill * (1 + d), tick)
