"""Pyramid grid R4 – grid math: range, spacing, layer counts, pyramid schedules, exchange rounding, minNotional."""
import math
from dataclasses import dataclass, field
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

M_MIN = 0.008
C_ATR = 0.65
WIDEN = 1.25
MAX_WIDEN = 4

# backtest constants per symbol (design R4): stepSize, tickSize, minNotional
FILTERS = {
    "BTCUSDT": (0.00001, 0.01, 5.0),
    "ETHUSDT": (0.0001, 0.01, 5.0),
    "BNBUSDT": (0.001, 0.0001, 5.0),
}


@dataclass(frozen=True)
class Layer:
    price: float
    qty: float

    @property
    def notional(self) -> float:
        return self.price * self.qty


@dataclass
class GridPlan:
    p0: float
    p_mid: float
    r: float
    top: float
    bottom: float
    m: float
    widenings: int = 0
    n_buy: int = 0
    n_sell: int = 0
    buy: list = field(default_factory=list)
    sell: list = field(default_factory=list)
    buy_side_dropped: bool = False
    sell_side_dropped: bool = False
    skipped_small: int = 0


def grid_range(p_mid: float, natr_w: float, k: float) -> tuple[float, float, float]:
    """Return (R, T, D)."""
    r = k / 2.0 * natr_w
    return r, p_mid / (1 - r), p_mid * (1 - r)


def spacing(atr_4h: float, p_mid: float, m_min: float = M_MIN, c: float = C_ATR) -> float:
    return max(m_min, c * atr_4h / p_mid)


def layer_counts(p0: float, bottom: float, top: float, m: float) -> tuple[int, int]:
    """Return (N_buy, N_sell). Negative or zero results become 0 layers."""
    lm = math.log(1 - m)
    n_buy = math.floor(math.log(bottom / p0) / lm + 1e-9) if bottom < p0 else 0
    n_sell = math.floor(math.log(p0 / top) / lm + 1e-9) if top > p0 else 0
    return max(n_buy, 0), max(n_sell, 0)


def sell_schedule(inventory: float, p0: float, m: float, n: int, k: float) -> list[tuple[float, float]]:
    """Unrounded (price, qty) per layer i=1..n. Prices S_i = P0 / (1-M)^i. Quantities sum to inventory."""
    if n < 1:
        return []
    base = inventory / (n + k * n * (n + 1) / 2)
    return [(p0 / (1 - m) ** i, base * (1 + k * i)) for i in range(1, n + 1)]


def buy_schedule(cash: float, p0: float, m: float, n: int, k: float) -> list[tuple[float, float]]:
    """Unrounded (price, qty) per layer j=1..n. Prices B_j = P0 (1-M)^j. Cost sums to cash."""
    if n < 1:
        return []
    prices = [p0 * (1 - m) ** j for j in range(1, n + 1)]
    base = cash / sum((1 + k * j) * b for j, b in enumerate(prices, 1))
    return [(b, base * (1 + k * j)) for j, b in enumerate(prices, 1)]


def floor_to(x: float, step: float) -> float:
    d = Decimal(str(step))
    # 1e-9 of a step absorbs float noise (0.035 computed as 0.03499999...) without ever rounding up a real fraction
    return float(((Decimal(repr(x)) / d) + Decimal("1e-9")).to_integral_value(rounding=ROUND_FLOOR) * d)


def ceil_to(x: float, step: float) -> float:
    d = Decimal(str(step))
    return float((Decimal(repr(x)) / d).to_integral_value(rounding=ROUND_CEILING) * d)


def round_buy(layers, step, tick) -> list[Layer]:
    """Buy prices floor to tick and quantities floor to step, so total cost never exceeds the cash."""
    return [Layer(floor_to(p, tick), floor_to(q, step)) for p, q in layers]


def round_sell(layers, step, tick) -> list[Layer]:
    """Sell prices ceil to tick (never sell cheaper than the ladder) and quantities floor to step."""
    return [Layer(ceil_to(p, tick), floor_to(q, step)) for p, q in layers]


def _layer1_ok(layers: list[Layer], min_notional: float) -> bool:
    return not layers or layers[0].notional >= min_notional


def build_plan(*, p0: float, p_mid: float, natr_w: float, atr_4h: float, k: float, k_buy: float, k_sell: float,
               inventory: float, cash: float, step: float, tick: float, min_notional: float,
               m_min: float = M_MIN, c: float = C_ATR) -> GridPlan:
    """Full rounded plan. Widens M by 1.25 (up to 4 times) while layer 1 of a side is below minNotional."""
    r, top, bottom = grid_range(p_mid, natr_w, k)
    m0 = spacing(atr_4h, p_mid, m_min, c)
    plan = GridPlan(p0=p0, p_mid=p_mid, r=r, top=top, bottom=bottom, m=m0)
    for attempt in range(MAX_WIDEN + 1):
        m = m0 * WIDEN ** attempt
        n_buy, n_sell = layer_counts(p0, bottom, top, m)
        buy = round_buy(buy_schedule(cash, p0, m, n_buy, k_buy), step, tick)
        sell = round_sell(sell_schedule(inventory, p0, m, n_sell, k_sell), step, tick)
        plan.m, plan.widenings, plan.n_buy, plan.n_sell = m, attempt, n_buy, n_sell
        plan.buy, plan.sell = buy, sell
        if _layer1_ok(buy, min_notional) and _layer1_ok(sell, min_notional):
            break
    else:
        if not _layer1_ok(plan.buy, min_notional):
            plan.buy, plan.buy_side_dropped = [], True
        if not _layer1_ok(plan.sell, min_notional):
            plan.sell, plan.sell_side_dropped = [], True
    # later single orders below minNotional (or zero qty) are skipped and counted
    for side in ("buy", "sell"):
        layers = getattr(plan, side)
        kept = [x for x in layers if x.qty > 0 and x.notional >= min_notional]
        plan.skipped_small += len(layers) - len(kept)
        setattr(plan, side, kept)
    return plan
