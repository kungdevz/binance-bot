"""Regime v3.0 R2 – concentrated 9-rung geometric ladder, ATR-adaptive profit step and the D2 upside lots (manual §3.1–3.2).

C_alloc = mu_d x 0.45 x C_op_start. Base: x_init = 0.20 x C_alloc bought as a taker at P_entry_0 = Open x (1 + s), split into
3 equal-quantity static sells at ceil(P_entry_0 (1 + delta_base_0)^k / tick) x tick, k = 1..3 (D2). Downside: 0.80 x C_alloc over
M = 9 rungs P_m = floor(P_0 r^m / tick) x tick, r = 0.82^(1/9), weights 1 + K (m - 1) / (M - 1), K = 0.5, P_0 = P_entry_0.
Quantities floor to stepSize; every order must meet minQty and minNotional (LadderError otherwise, never a silent skip).
"""
from dataclasses import dataclass
from typing import List, Tuple

from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.harvester.ladder import LadderError, weights
from grid_bot.strategy.pyramid.grid_math import ceil_to, floor_to

from . import config as C

__all__ = ["LadderError", "Rung", "Ladder", "c_alloc", "delta_base", "rung_ratio", "raw_levels", "rung_weights",
           "rung_notionals", "upside_targets", "check_order", "build_ladder"]


@dataclass(frozen=True)
class Rung:
    m: int
    price: float           # unskewed buy price (floored to tick)
    usdt: float            # planned notional u_m
    qty: float             # floor(u_m / price) to stepSize

    @property
    def notional(self) -> float:
        return self.qty * self.price


@dataclass(frozen=True)
class Ladder:
    p0: float
    c_alloc: float
    rungs: Tuple[Rung, ...]


def c_alloc(mu: float, c_op_start: float) -> float:
    if mu not in (C.MAYER_MU_HIGH, 1.0):
        raise ValueError(f"mu must be {C.MAYER_MU_HIGH} or 1.0, got {mu}")
    return mu * C.E_MAX * c_op_start


def delta_base(atr_1d: float, close: float) -> float:
    """max(0.022, 0.60 x ATR_1d / Close)."""
    if not (atr_1d == atr_1d and close > 0):
        raise ValueError("delta_base needs a finite ATR_1d and a positive close")
    return max(C.DELTA_BASE_MIN, C.DELTA_ATR_MULT * atr_1d / close)


def rung_ratio() -> float:
    return (1 - C.D_MAX) ** (1 / C.M_RUNGS)


def raw_levels(p0: float) -> List[float]:
    r = rung_ratio()
    return [p0 * r ** m for m in range(1, C.M_RUNGS + 1)]


def rung_weights() -> List[float]:
    w = weights(C.M_RUNGS, C.K_SLOPE)
    s = sum(w)
    return [x / s for x in w]


def rung_notionals(alloc: float) -> List[float]:
    grid = (1 - C.X_INIT_SHARE) * alloc
    return [grid * w for w in rung_weights()]


def upside_targets(p_entry: float, delta0: float, tick: float) -> List[float]:
    """D2: ceil(P_entry_0 (1 + delta_base_0)^k / tick) x tick for k = 1..3."""
    return [ceil_to(p_entry * (1 + delta0) ** k, tick) for k in range(1, C.N_UPSIDE_LOTS + 1)]


def check_order(qty: float, price: float, flt: F.Filters, what: str) -> None:
    if qty < flt.min_qty or qty * price < flt.min_notional:
        raise LadderError(f"{what}: {qty} x {price} = {qty * price:.6f} USDT below minNotional {flt.min_notional} or minQty {flt.min_qty}")


def build_ladder(p0: float, alloc: float, flt: F.Filters) -> Ladder:
    """Rounded downside ladder anchored at p0 (= P_entry_0). Buy prices strictly decreasing, each order exchange-valid."""
    rungs, prev = [], None
    for m, (lvl, u) in enumerate(zip(raw_levels(p0), rung_notionals(alloc)), 1):
        p = floor_to(lvl, flt.tick)
        if p <= 0 or (prev is not None and p >= prev):
            raise LadderError(f"rung {m}: price {p} not strictly below rung {m - 1} ({prev}); tickSize {flt.tick} too coarse")
        q = floor_to(u / p, flt.step)
        check_order(q, p, flt, f"rung {m}")
        rungs.append(Rung(m, p, u, q))
        prev = p
    return Ladder(p0, alloc, tuple(rungs))
