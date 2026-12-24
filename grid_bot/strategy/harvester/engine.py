"""Harvester R4 – LIFO lot engine: independent rungs, static base lots, paired maker sells, 80/20 profit split, ledger.

Rung i: ARMED_BUY (resting buy at P_buy[i], fixed qty) -> HOLDING_LOT (paired sell at P_sell[i]) -> ARMED_BUY (re-armed) ...
Base lot m: HOLDING_BASE (resting sell at P0 (1 + m step_pct)) -> SOLD, never re-bought within the cycle.
An order created in bar t (paired sell after a buy fill, re-armed buy after a sell fill) can fill from bar t + 1 only.
Resting sells are never cancelled while the cycle is active. Fills: `pyramid.fills.walk_bar` (maker with penetration, gap at open
as taker, bar path, buy fee in coin); the engine offers one buy (the highest eligible armed rung) and one sell (the lowest eligible
resting sell) at a time and is asked again after every fill.

Money: operating cash (buys, returned principal), reserve (20% of each profitable close; idle until a re-anchor, R5),
wallet (80%; never funds an order). Combined equity = cash + reserve + wallet + coin x close.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import grid_bot.strategy.pyramid.fills as FL

from . import filters as F
from .config import HarvesterConfig
from .ladder import DustPool, Ladder, sell_qty, split_base

ARMED_BUY, HOLDING_LOT = "ARMED_BUY", "HOLDING_LOT"
HOLDING_BASE, SOLD = "HOLDING_BASE", "SOLD"


@dataclass
class RungState:
    i: int
    buy_price: float
    sell_price: float
    qty: float
    state: str = ARMED_BUY
    since: int = -1                 # bar in which the current order was created (fills from since + 1)
    lot_coin: float = 0.0           # coin the paired sell sells
    lot_cost: float = 0.0           # USDT cost of that coin (buy fee included through the coin received)
    cycles: int = 0                 # completed buy -> sell round trips


@dataclass
class BaseLotState:
    m: int
    sell_price: float
    coin: float
    cost: float
    state: str = HOLDING_BASE
    since: int = -1


@dataclass
class Close:
    """One closed lot."""
    bar: int
    kind: str                        # "rung" | "base"
    ref: int                         # rung i or base lot m
    proceeds: float
    cost: float
    realized: float
    to_wallet: float
    to_reserve: float
    taker: bool


@dataclass
class HarvesterEngine:
    cfg: HarvesterConfig
    cash: float
    flt: Optional[F.Filters] = None
    reserve: float = 0.0
    wallet: float = 0.0
    realized: float = 0.0
    bar: int = -1
    rungs: List[RungState] = field(default_factory=list)
    base: List[BaseLotState] = field(default_factory=list)
    dust: DustPool = field(default_factory=DustPool)
    closes: List[Close] = field(default_factory=list)
    buys: int = 0
    taker_fills: int = 0
    fees: float = 0.0
    coin_in: float = 0.0             # coin received by all buys (net of the fee in coin)
    coin_out: float = 0.0            # coin sold
    active: bool = False
    ladder: Optional[Ladder] = None

    def __post_init__(self):
        self.flt = self.flt or F.get(self.cfg.symbol, self.cfg.period)
        if (self.cfg.maker_fee, self.cfg.taker_fee, self.cfg.delta) != (FL.MAKER_FEE, FL.TAKER_FEE, FL.DELTA):
            raise ValueError("config fees / delta must match grid_bot.strategy.pyramid.fills")

    # ---- cycle setup -----------------------------------------------------------------------------------------
    def open_cycle(self, ladder: Ladder, base_fill: FL.Fill, bar: int) -> None:
        """Book the base purchase (bought by R5 at open of `bar`), split it into the static lots and arm every rung from `bar`.
        Orders placed in `bar` fill from bar + 1."""
        if self.active:
            raise RuntimeError("cycle already active")
        self.ladder, self.bar, self.active = ladder, bar, True
        cost = -base_fill.cash_delta
        self.cash += base_fill.cash_delta
        self._fee(base_fill)
        if base_fill.kind != "maker":
            self.taker_fills += 1
        self.coin_in += base_fill.coin_delta
        lots, dust = split_base(base_fill.coin_delta, len(ladder.base_lots), self.flt.step)
        per = cost / base_fill.coin_delta if base_fill.coin_delta > 0 else 0.0
        self.dust.add(dust, dust * per)
        self.base = []
        for lot, b in zip(lots, ladder.base_lots):
            st = BaseLotState(b.m, b.sell_price, lot, lot * per, since=bar)
            self._attach_dust(st)
            self.base.append(st)
        self.rungs = [RungState(r.i, r.buy_price, r.sell_price, r.qty, since=bar) for r in ladder.rungs]
        if self.cash < -1e-9:
            raise RuntimeError("base purchase overdrew operating cash")

    def cancel_buys(self) -> None:
        """End of cycle (R5): armed rung buys are cancelled; must only be called when no lot is held."""
        if self.lots_held():
            raise RuntimeError("cannot cancel buys while lots are held")
        self.rungs, self.base, self.active = [], [], False

    # ---- orders for the fill walker ---------------------------------------------------------------------------
    def _eligible(self, since: int) -> bool:
        return since < self.bar

    def best_buy(self) -> Optional[Tuple[float, float, tuple]]:
        c = [r for r in self.rungs if r.state == ARMED_BUY and self._eligible(r.since) and r.qty * r.buy_price <= self.cash + 1e-9]
        if not c:
            return None
        r = max(c, key=lambda x: x.buy_price)
        return r.buy_price, r.qty, ("R", r.i, r.since)

    def best_sell(self) -> Optional[Tuple[float, float, tuple]]:
        c = [(r.sell_price, r.lot_coin, ("R", r.i, r.since)) for r in self.rungs if r.state == HOLDING_LOT and self._eligible(r.since)]
        c += [(b.sell_price, b.coin, ("B", b.m, b.since)) for b in self.base if b.state == HOLDING_BASE and self._eligible(b.since) and b.coin > 0]
        return min(c, key=lambda x: x[0]) if c else None

    # ---- fills ---------------------------------------------------------------------------------------------------
    def _fee(self, f: FL.Fill) -> None:
        self.fees += f.fee * f.price if f.side == "buy" else f.fee

    def _attach_dust(self, holder) -> None:
        q, cost = self.dust.take(self.flt.step)
        if q > 0:
            if isinstance(holder, RungState):
                holder.lot_coin += q
                holder.lot_cost += cost
            else:
                holder.coin += q
                holder.cost += cost

    def apply(self, f: FL.Fill) -> None:
        kind, ref, _ = f.key
        if f.kind != "maker":
            self.taker_fills += 1
        self._fee(f)
        if f.side == "buy":
            r = self.rungs[ref - 1]
            assert kind == "R" and r.state == ARMED_BUY
            cost = -f.cash_delta
            self.cash += f.cash_delta
            self.coin_in += f.coin_delta
            q, d = sell_qty(f.coin_delta, self.flt.step)
            per = cost / f.coin_delta
            r.lot_coin, r.lot_cost = q, q * per
            self.dust.add(d, d * per)
            self._attach_dust(r)
            r.state, r.since = HOLDING_LOT, self.bar
            self.buys += 1
            if self.cash < -1e-9:
                raise RuntimeError("buy overdrew operating cash")
            return
        if kind == "R":
            r = self.rungs[ref - 1]
            assert r.state == HOLDING_LOT
            cost, r.lot_coin, r.lot_cost = r.lot_cost, 0.0, 0.0
            r.state, r.since = ARMED_BUY, self.bar
            r.cycles += 1
        else:
            b = self.base[ref - 1]
            assert b.state == HOLDING_BASE
            cost, b.coin, b.cost = b.cost, 0.0, 0.0
            b.state, b.since = SOLD, self.bar
        self._book_close(kind, ref, f, cost)

    def _book_close(self, kind: str, ref: int, f: FL.Fill, cost: float) -> None:
        self.coin_out += f.qty
        proceeds = f.cash_delta
        realized = proceeds - cost
        self.realized += realized
        if realized > 0:
            w = self.cfg.profit_to_wallet * realized
            self.wallet += w
            self.reserve += realized - w
            self.cash += cost                         # exact principal back to operating cash
        else:
            w = 0.0
            self.cash += proceeds                     # a loss (gap fills only) stays in operating cash
        self.closes.append(Close(self.bar, "rung" if kind == "R" else "base", ref, proceeds, cost, realized, w,
                                 realized - w if realized > 0 else 0.0, f.kind != "maker"))

    def run_bar(self, t: int, o: float, h: float, l: float, c: float) -> List[FL.Fill]:
        """Walk bar t. Orders created in bar t are not offered again in bar t."""
        self.bar = t
        if not self.active:
            return []
        applied: List[FL.Fill] = []

        def triggers(fills):
            for x in fills[len(applied):]:
                self.apply(x)
                applied.append(x)
            b, s = self.best_buy(), self.best_sell()
            return (None if b is None else FL.Trigger(b[0], b[1], b[2]), None if s is None else FL.Trigger(s[0], s[1], s[2]))

        out = FL.walk_bar(o, h, l, c, triggers, cost_mult=self.cfg.cost_mult, delta=self.cfg.delta)
        triggers(out)
        return out

    # ---- ledger --------------------------------------------------------------------------------------------------
    def coin_held(self) -> float:
        return sum(r.lot_coin for r in self.rungs) + sum(b.coin for b in self.base) + self.dust.coin

    def cost_held(self) -> float:
        return sum(r.lot_cost for r in self.rungs) + sum(b.cost for b in self.base) + self.dust.cost

    def lots_held(self) -> int:
        return sum(r.state == HOLDING_LOT for r in self.rungs) + sum(b.state == HOLDING_BASE for b in self.base)

    def equity(self, close: float) -> float:
        return self.cash + self.reserve + self.wallet + self.coin_held() * close

    def cashflow_gap(self, capital: float, close: float) -> float:
        """equity - capital - (sum realized + coin x close - cost of held coin). Must be 0."""
        return self.equity(close) - capital - (self.realized + self.coin_held() * close - self.cost_held())
