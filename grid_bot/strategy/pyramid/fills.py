"""Pyramid grid R5 – fills: maker grid fills, gap at open, path walk inside a bar, bulk taker fills with slippage."""
import math
from dataclasses import dataclass
from typing import Callable, Optional

DELTA = 0.0003       # penetration needed beyond the trigger (0.03%)
MAKER_FEE = 0.001
TAKER_FEE = 0.001
ALPHA = 0.10
ETA = 0.20
S_SPREAD = {"BTCUSDT": 0.00015, "ETHUSDT": 0.00015, "BNBUSDT": 0.0002}


@dataclass(frozen=True)
class Trigger:
    """A resting grid order. `origin` is the key of the fill this order closes (blocks same-bar round trips)."""
    price: float
    qty: float
    key: Optional[object] = None
    origin: Optional[object] = None
    bulk: bool = False       # taker order after unlock: price = base * (1 +/- slip), taker fee
    slip: float = 0.0


@dataclass(frozen=True)
class Fill:
    side: str            # "buy" | "sell"
    kind: str            # "maker" | "gap" | "bulk"
    price: float
    qty: float           # coin quantity ordered (Q)
    coin_delta: float    # buy: +Q(1-f) (fee in coin); sell: -Q
    cash_delta: float    # buy: -Q*price; sell: +Q*price*(1-f)
    fee: float           # buy: in coin; sell: in cash
    key: Optional[object] = None
    origin: Optional[object] = None


def _fee_rate(kind: str, cost_mult: float) -> float:
    return (MAKER_FEE if kind == "maker" else TAKER_FEE) * cost_mult


def make_fill(side: str, kind: str, price: float, qty: float, cost_mult: float = 1.0,
              key=None, origin=None) -> Fill:
    f = _fee_rate(kind, cost_mult)
    if side == "buy":
        return Fill(side, kind, price, qty, qty * (1 - f), -qty * price, qty * f, key, origin)
    return Fill(side, kind, price, qty, -qty, qty * price * (1 - f), qty * price * f, key, origin)


def bar_path(o: float, h: float, l: float, c: float, adverse: bool = False) -> list[float]:
    """Price path inside one bar. Up bar (c >= o, doji counts as up): O-L-H-C; down bar: O-H-L-C. Adverse reverses the middle."""
    up = c >= o
    if adverse:
        up = not up
    return [o, l, h, c] if up else [o, h, l, c]


def maker_hit(side: str, low: float, high: float, trigger: float, delta: float = DELTA) -> bool:
    """True when the bar penetrates the trigger by delta (touch alone does not fill)."""
    return low <= trigger * (1 - delta) if side == "buy" else high >= trigger * (1 + delta)


def walk_bar(o: float, h: float, l: float, c: float,
             triggers: Callable[[list], tuple],
             adverse: bool = False, cost_mult: float = 1.0, delta: float = DELTA,
             max_fills: int = 1000) -> list[Fill]:
    """Walk one bar and return its grid fills in order.

    `triggers(fills_so_far)` returns (buy Trigger | None, sell Trigger | None) for the current state.
    The engine recomputes triggers from the fills so far, so every fill moves the ladder and the walk continues
    from the fill price. A trigger whose `origin` was filled on the opposite side in this bar is skipped
    (no round trip inside one bar). Adverse mode: reversed path and at most one fill per side per bar.
    """
    fills: list[Fill] = []

    def usable(trig, side):
        if trig is None or len(fills) >= max_fills:
            return False
        if adverse and any(f.side == side for f in fills):
            return False
        if trig.key is not None and any(f.key == trig.key for f in fills):
            return False  # one resting order fills once
        opposite = {f.key for f in fills if f.side != side and f.key is not None}
        return trig.origin is None or trig.origin not in opposite

    def add(side, kind, price, trig):
        if trig.bulk:
            price = price * (1 + trig.slip) if side == "buy" else price * (1 - trig.slip)
            kind = "bulk"
        fills.append(make_fill(side, kind, price, trig.qty, cost_mult, trig.key, trig.origin))

    # gap fills at the open (taker fee, no extra slippage)
    while True:
        b, s = triggers(fills)
        if usable(b, "buy") and o <= b.price:
            add("buy", "gap", o, b)
        elif usable(s, "sell") and o >= s.price:
            add("sell", "gap", o, s)
        else:
            break

    path = bar_path(o, h, l, c, adverse)
    pos = o
    for z in path[1:]:
        while True:
            b, s = triggers(fills)
            if z < pos and usable(b, "buy") and z <= b.price * (1 - delta):
                add("buy", "maker", b.price, b)
                pos = min(pos, b.price)
            elif z > pos and usable(s, "sell") and z >= s.price * (1 + delta):
                add("sell", "maker", s.price, s)
                pos = max(pos, s.price)
            else:
                break
        pos = z
    return fills


def slippage(symbol: str, qty: float, atr_1h: float, close: float, volume_1h: float,
             cost_mult: float = 1.0) -> float:
    """S_total = S_spread + a*(ATR_1m/C) + eta*(ATR_1m/C)*sqrt(Q/V_1m); ATR_1m = ATR_1h/sqrt(60); V_1m = V_1h/60."""
    atr_1m = atr_1h / math.sqrt(60)
    v_1m = volume_1h / 60
    ratio = atr_1m / close
    impact = ETA * ratio * math.sqrt(qty / v_1m) if v_1m > 0 else 0.0
    return (S_SPREAD[symbol] + ALPHA * ratio + impact) * cost_mult


def bulk_fill(side: str, symbol: str, trigger: float, qty: float, atr_1h: float, close: float,
              volume_1h: float, cost_mult: float = 1.0, key=None) -> Fill:
    """Taker fill after unlock: buy at trigger*(1+S), sell at trigger*(1-S), taker fee (both scaled by cost_mult)."""
    s = slippage(symbol, qty, atr_1h, close, volume_1h, cost_mult)
    price = trigger * (1 + s) if side == "buy" else trigger * (1 - s)
    return make_fill(side, "bulk", price, qty, cost_mult, key)
