"""Harvester R3 – ladder math and exchange precision.

Rung i (1..N): buy at P_buy[i] = P0 x floor^(i / N), paired sell at P_buy[i] x (1 + step_pct); notional q_usdt[i] = G x w_i / sum(w),
w_i = 1 + K (i - 1) / (N - 1). Base: X_init split into 5 lots selling at P0 x (1 + m x step_pct), m = 1..5.
Rounding: buy prices floor and sell prices ceil to tickSize (never sell below the target), quantities floor to stepSize; every
order must be >= 2 x minNotional and >= minQty, else the ladder is invalid (LadderError, never a silent skip).
"""
from dataclasses import dataclass
from typing import List, Tuple

from grid_bot.strategy.pyramid.grid_math import ceil_to, floor_to

from . import filters as F
from .config import HarvesterConfig
from .tiers import Tier

NOTIONAL_MULT = 2.0


class LadderError(ValueError):
    pass


@dataclass(frozen=True)
class Rung:
    i: int
    buy_price: float
    sell_price: float
    q_usdt: float          # planned notional
    qty: float             # rounded buy quantity

    @property
    def notional(self) -> float:
        return self.qty * self.buy_price


@dataclass(frozen=True)
class BaseLot:
    m: int
    sell_price: float
    usdt: float            # planned share of X_init


@dataclass(frozen=True)
class Ladder:
    p0: float
    operating: float       # operating capital of the cycle
    rungs: Tuple[Rung, ...]
    base_lots: Tuple[BaseLot, ...]
    x_init_usdt: float
    buffer_usdt: float
    rec_usdt: float = 0.0      # v2.1: sub-floor recycler budget (0 in v2.0)


# ---- unrounded math -----------------------------------------------------------------------------------------
def buy_levels(p0: float, tier: Tier) -> List[float]:
    return [p0 * tier.floor ** (i / tier.n_rungs) for i in range(1, tier.n_rungs + 1)]


def spacing(tier: Tier) -> float:
    return 1 - tier.floor ** (1 / tier.n_rungs)


def weights(n: int, k: float) -> List[float]:
    return [1 + k * (i - 1) / (n - 1) for i in range(1, n + 1)]


def rung_notionals(grid_usdt: float, n: int, k: float) -> List[float]:
    w = weights(n, k)
    s = sum(w)
    return [grid_usdt * x / s for x in w]


# ---- rounded ladder -------------------------------------------------------------------------------------------
def _check(qty: float, price: float, f: F.Filters, what: str) -> None:
    if qty < f.min_qty or qty * price < NOTIONAL_MULT * f.min_notional:
        raise LadderError(f"{what}: {qty} x {price} = {qty * price:.4f} USDT < {NOTIONAL_MULT} x minNotional {f.min_notional} or < minQty")


def build(cfg: HarvesterConfig, p0: float, operating: float = None, flt: F.Filters = None) -> Ladder:
    """Rounded ladder for a cycle anchored at p0 with the cycle's operating capital (default: cfg.capital)."""
    tier, c = cfg.tier, (cfg.capital if operating is None else operating)
    f = flt or F.get(cfg.symbol, cfg.period)
    grid_usdt, x_usdt = tier.grid * c, tier.x_init * c
    rungs = []
    for i, (lvl, q) in enumerate(zip(buy_levels(p0, tier), rung_notionals(grid_usdt, tier.n_rungs, cfg.k)), 1):
        bp = floor_to(lvl, f.tick)
        sp = ceil_to(bp * (1 + cfg.step_pct), f.tick)
        qty = floor_to(q / bp, f.step)
        _check(qty, bp, f, f"rung {i}")
        rungs.append(Rung(i, bp, sp, q, qty))
    lot_usdt = x_usdt / tier.base_lots
    lots = []
    for m in range(1, tier.base_lots + 1):
        _check(floor_to(lot_usdt / p0, f.step), p0, f, f"base lot {m}")
        lots.append(BaseLot(m, ceil_to(p0 * (1 + m * cfg.step_pct), f.tick), lot_usdt))
    rec_usdt = tier.rec * c
    if tier.n_rec:                                               # v2.1: the slot size must be a valid order at the cycle anchor
        _check(floor_to(rec_usdt / tier.n_rec / p0, f.step), p0, f, "recycler slot")
    return Ladder(p0, c, tuple(rungs), tuple(lots), x_usdt, c - grid_usdt - x_usdt - rec_usdt, rec_usdt)


def rec_slots(cfg: HarvesterConfig, c_op: float = None) -> List[float]:
    """v2.1 recycler slot notionals: C_rec split equally over N_rec slots ([] in v2.0)."""
    tier, c = cfg.tier, (cfg.capital if c_op is None else c_op)
    return [tier.rec * c / tier.n_rec] * tier.n_rec if tier.n_rec else []


def check_rec_slot(cfg: HarvesterConfig, price: float, c_op: float = None, flt: F.Filters = None) -> None:
    """Raise LadderError when a recycler slot quoted at `price` is below 2 x minNotional or minQty after rounding."""
    slots = rec_slots(cfg, c_op)
    if not slots:
        return
    f = flt or F.get(cfg.symbol, cfg.period)
    bp = floor_to(price, f.tick)
    _check(floor_to(slots[0] / bp, f.step), bp, f, "recycler slot")


def split_base(net_coin: float, n_lots: int, step: float) -> Tuple[List[float], float]:
    """Split the bought base (net of the fee in coin) into n equal lots floored to stepSize; return (lots, dust)."""
    lot = floor_to(net_coin / n_lots, step)
    return [lot] * n_lots, max(net_coin - lot * n_lots, 0.0)


def sell_qty(net_coin: float, step: float) -> Tuple[float, float]:
    """Quantity a lot can sell (floored to stepSize) and the dust left (< one step)."""
    q = floor_to(net_coin, step)
    return q, max(net_coin - q, 0.0)


class DustPool:
    """Sub-step coin left by fee-in-coin and flooring, with its cost share. Attached to a later sell once it reaches a step."""

    def __init__(self):
        self.coin = 0.0
        self.cost = 0.0

    def add(self, coin: float, cost: float) -> None:
        self.coin += coin
        self.cost += cost

    def take(self, step: float) -> Tuple[float, float]:
        """Whole steps of dust that can join a sell, with their cost share; the rest stays."""
        q = floor_to(self.coin, step)
        if q <= 0:
            return 0.0, 0.0
        share = self.cost * q / self.coin
        self.coin -= q
        self.cost -= share
        return q, share

    def blocks_sellout(self, price: float, min_notional: float) -> bool:
        """Dust never blocks a sell-out unless it is itself a tradeable order."""
        return self.coin * price >= min_notional


# ---- worst-case drawdown bound ------------------------------------------------------------------------------------
def worst_case_drawdown(tier: Tier, k: float, price_frac: float, fee: float = 0.001, rec_price_frac: float = 0.85) -> float:
    """Loss of capital share when the base and every rung are filled and price sits at price_frac x P0 (no profits yet).
    v2.1: below the floor all recycler slots are also filled, at an average rec_price_frac x P_floor (no bounce)."""
    q = rung_notionals(tier.grid, tier.n_rungs, k)
    filled = [(qi, lv) for qi, lv in zip(q, buy_levels(1.0, tier)) if lv >= price_frac]
    coin = tier.x_init * (1 - fee) + sum(qi / lv * (1 - fee) for qi, lv in filled)
    spent = tier.x_init + sum(qi for qi, _ in filled)
    if tier.rec and price_frac < tier.floor:
        coin += tier.rec * (1 - fee) / (rec_price_frac * tier.floor)
        spent += tier.rec
    return spent - coin * price_frac


def crash_for_drawdown(tier: Tier, k: float, target: float, fee: float = 0.001, rec_price_frac: float = 0.85) -> float:
    """Price fraction of P0 at which the worst-case drawdown reaches target (bisection on price below the floor)."""
    lo, hi = 0.0, tier.floor
    if worst_case_drawdown(tier, k, hi, fee, rec_price_frac) >= target:
        return hi
    for _ in range(80):
        mid = (lo + hi) / 2
        if worst_case_drawdown(tier, k, mid, fee, rec_price_frac) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2
