"""Regime v3.0 R2 – GridCycle: LIFO lot state of one ACTIVE cycle (D2 upside lots, 9 downside rungs, skew, freeze, taker exit).

Rung m: ARMED_BUY -> HOLDING_LOT (sell at the lot target) -> ARMED_BUY ...; while frozen (DEFENSIVE_FREEZE) armed buys are
CANCELLED and a sold lot goes to CANCELLED; REARM_BUYS restores them. Upside lot k: HOLDING_BASE -> SOLD, never re-bought.
An order created in bar t fills from bar t + 1 (no same-bar round trip). Fills: `pyramid.fills.walk_bar` (maker with
penetration, gap at open as taker, buy fee in coin), one best buy and one best sell offered at a time (Harvester engine pattern).

Money: the cycle works with `cash` drawn from C_alloc. A profitable close returns exactly its cost to `cash` and hands the
profit out as a `CloseRec` (R3 splits it); a loss and a taker exit return the proceeds. No vault logic here (R3).
Identity: cash + cost_held + handed_out = C_alloc + realized_total. Coin: coin_in + carried dust = coin_out + coin_held.
"""
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

import grid_bot.strategy.pyramid.fills as FL
from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.harvester.ladder import DustPool, sell_qty, split_base
from grid_bot.strategy.pyramid.grid_math import floor_to

from . import config as C
from . import skew as SK
from .ladder import build_ladder, c_alloc, check_order, delta_base, upside_targets

ARMED_BUY, HOLDING_LOT, CANCELLED = "ARMED_BUY", "HOLDING_LOT", "CANCELLED"
HOLDING_BASE, SOLD = "HOLDING_BASE", "SOLD"


@dataclass
class RungState:
    m: int
    base_price: float          # unskewed buy price
    usdt: float                # planned notional u_m
    price: float               # quoted buy price (skewed when q > 0.50)
    qty: float                 # quoted buy quantity
    state: str = ARMED_BUY
    since: int = -1
    lot_coin: float = 0.0
    lot_cost: float = 0.0
    fill_price: float = 0.0
    delta: float = 0.0         # delta_base locked at the fill
    sell_price: float = 0.0
    trips: int = 0


@dataclass
class UpsideLot:
    k: int
    sell_price: float          # static (D2)
    coin: float
    cost: float
    state: str = HOLDING_BASE
    since: int = -1


@dataclass(frozen=True)
class CloseRec:
    bar: int
    kind: str                  # "rung" | "upside" | "exit"
    ref: int
    qty: float
    price: float
    proceeds: float
    cost: float
    realized: float
    taker: bool


@dataclass(frozen=True)
class ExitResult:
    bar: int
    qty: float
    price: float
    proceeds: float            # S_exit
    cost: float                # Cost_held
    loss: float                # L_actual = Cost_held - S_exit


@dataclass
class GridCycle:
    flt: F.Filters
    cost_mult: float = 1.0
    dust: DustPool = field(default_factory=DustPool)
    active: bool = False
    frozen: bool = False
    bar: int = -1
    p0: float = 0.0
    alloc: float = 0.0
    delta0: float = 0.0
    delta_now: float = 0.0
    q_last: float = 0.0
    cash: float = 0.0
    rungs: List[RungState] = field(default_factory=list)
    upside: List[UpsideLot] = field(default_factory=list)
    closes: List[CloseRec] = field(default_factory=list)
    handed_out: float = 0.0
    realized_total: float = 0.0
    fees: float = 0.0
    coin_in: float = 0.0
    coin_out: float = 0.0
    coin_carried: float = 0.0
    listener: Optional[Callable[[CloseRec], None]] = None   # R3 session: called after each lot close (not exits)

    # ---- start --------------------------------------------------------------------------------------------------
    def start(self, bar: int, open_price: float, slip: float, mu: float, c_op_start: float, atr_1d: float, close: float) -> FL.Fill:
        """START_CYCLE at the open of `bar` (decided at the previous close, whose ATR_1d / Close lock delta_base_0)."""
        if self.active:
            raise RuntimeError("cycle already active")
        open_price, slip, mu, c_op_start, atr_1d, close = map(float, (open_price, slip, mu, c_op_start, atr_1d, close))   # numpy -> float (Decimal rounding)
        alloc = c_alloc(mu, c_op_start)
        d0 = delta_base(atr_1d, close)
        px = open_price * (1 + slip)
        qty = floor_to(C.X_INIT_SHARE * alloc / px, self.flt.step)
        check_order(qty, px, self.flt, "initial base buy")
        fill = FL.make_fill("buy", "taker", px, qty, self.cost_mult)
        cost = -fill.cash_delta
        lots, dust = split_base(fill.coin_delta, C.N_UPSIDE_LOTS, self.flt.step)
        targets = upside_targets(px, d0, self.flt.tick)
        for k, (lot, tgt) in enumerate(zip(lots, targets), 1):
            check_order(lot, tgt, self.flt, f"upside lot {k}")
        ladder = build_ladder(px, alloc, self.flt)
        per = cost / fill.coin_delta
        self.coin_carried = self.dust.coin
        self.dust.add(dust, dust * per)
        self.active, self.frozen, self.bar, self.p0, self.alloc = True, False, bar, px, alloc
        self.delta0 = self.delta_now = d0
        self.q_last = 0.0
        self.cash = alloc - cost
        self.fees = fill.fee * px
        self.coin_in, self.coin_out = fill.coin_delta, 0.0
        self.handed_out = self.realized_total = 0.0
        self.closes = []
        self.upside = [UpsideLot(k, tgt, lot, lot * per, since=bar) for k, (lot, tgt) in enumerate(zip(lots, targets), 1)]
        self.rungs = [RungState(r.m, r.price, r.usdt, r.price, r.qty, since=bar) for r in ladder.rungs]
        return fill

    # ---- state queries --------------------------------------------------------------------------------------------
    def held_rungs(self) -> List[RungState]:
        return [r for r in self.rungs if r.state == HOLDING_LOT]

    def held_upside(self) -> List[UpsideLot]:
        return [u for u in self.upside if u.state == HOLDING_BASE]

    def n_lots_held(self) -> int:
        return len(self.held_rungs()) + len(self.held_upside())

    def cost_held(self) -> float:
        return sum(r.lot_cost for r in self.held_rungs()) + sum(u.cost for u in self.held_upside()) + self.dust.cost

    def coin_held(self) -> float:
        return sum(r.lot_coin for r in self.held_rungs()) + sum(u.coin for u in self.held_upside()) + self.dust.coin

    def armed_notional(self) -> float:
        return sum(r.qty * r.price for r in self.rungs if r.state == ARMED_BUY)

    @property
    def sold_out(self) -> bool:
        return self.active and self.n_lots_held() == 0

    def pop_closes(self) -> List[CloseRec]:
        out, self.closes = self.closes, []
        return out

    # ---- orders for the fill walker -------------------------------------------------------------------------------
    def _eligible(self, since: int) -> bool:
        return since < self.bar

    def best_buy(self) -> Optional[Tuple[float, float, tuple]]:
        if self.frozen:
            return None
        c = [(r.price, r.qty, ("R", r.m, r.since)) for r in self.rungs
             if r.state == ARMED_BUY and self._eligible(r.since) and r.qty * r.price <= self.cash + 1e-9]
        return max(c, key=lambda x: x[0]) if c else None

    def best_sell(self) -> Optional[Tuple[float, float, tuple]]:
        c = [(r.sell_price, r.lot_coin, ("R", r.m, r.since)) for r in self.held_rungs() if self._eligible(r.since)]
        c += [(u.sell_price, u.coin, ("U", u.k, u.since)) for u in self.held_upside() if self._eligible(u.since)]
        return min(c, key=lambda x: x[0]) if c else None

    def _attach_dust(self, r: RungState) -> None:
        q, cost = self.dust.take(self.flt.step)
        r.lot_coin += q
        r.lot_cost += cost

    def apply(self, f: FL.Fill) -> None:
        kind, ref, _ = f.key
        self.fees += f.fee * f.price if f.side == "buy" else f.fee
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
            r.fill_price, r.delta = f.price, self.delta_now
            r.sell_price = SK.sell_target(f.price, r.delta, self.q_last, self.flt.tick)
            r.state, r.since = HOLDING_LOT, self.bar
            if self.cash < -1e-9:
                raise RuntimeError("buy overdrew cycle cash")
            return
        if kind == "R":
            r = self.rungs[ref - 1]
            assert r.state == HOLDING_LOT
            cost = r.lot_cost
            r.lot_coin = r.lot_cost = 0.0
            r.state, r.since = (CANCELLED if self.frozen else ARMED_BUY), self.bar
            r.trips += 1
        else:
            u = self.upside[ref - 1]
            assert kind == "U" and u.state == HOLDING_BASE
            cost, u.coin, u.cost = u.cost, 0.0, 0.0
            u.state, u.since = SOLD, self.bar
        self._book(kind, ref, f, cost)

    def _book(self, kind: str, ref: int, f: FL.Fill, cost: float, exit_: bool = False) -> None:
        self.coin_out += f.qty
        proceeds = f.cash_delta
        realized = proceeds - cost
        self.realized_total += realized
        if realized > 0 and not exit_:
            self.cash += cost                 # exact principal back; the profit is handed to the R3 split
            self.handed_out += realized
        else:
            self.cash += proceeds             # a loss, and every taker exit (D1: S_exit credits C_op)
        name = "exit" if exit_ else {"R": "rung", "U": "upside"}[kind]
        rec = CloseRec(self.bar, name, ref, f.qty, f.price, proceeds, cost, realized, f.kind != "maker")
        self.closes.append(rec)
        if self.listener is not None and not exit_:
            self.listener(rec)                # R3: split right after the close, before the next fill of the bar

    # ---- bar loop -------------------------------------------------------------------------------------------------
    def on_bar(self, bar: int, o: float, h: float, l: float, c: float) -> List[FL.Fill]:
        """Intra-bar fills of bar `bar`. Orders created in this bar are not offered again in it."""
        self.bar = bar
        if not self.active:
            return []
        o, h, l, c = float(o), float(h), float(l), float(c)
        applied: List[FL.Fill] = []

        def triggers(fills):
            for x in fills[len(applied):]:
                self.apply(x)
                applied.append(x)
            b, s = self.best_buy(), self.best_sell()
            return (None if b is None else FL.Trigger(b[0], b[1], b[2]), None if s is None else FL.Trigger(s[0], s[1], s[2]))

        out = FL.walk_bar(o, h, l, c, triggers, cost_mult=self.cost_mult)
        triggers(out)
        return out

    def on_close(self, bar: int, atr_1d: float, close: float) -> float:
        """Bar close: lock delta_base for later fills, compute q_t and re-quote (skew from unskewed values). Returns q_t."""
        if not self.active:
            return 0.0
        atr_1d, close = float(atr_1d), float(close)
        self.delta_now = delta_base(atr_1d, close)
        q = SK.q_ratio(self.cost_held(), self.alloc)
        self.q_last = q
        prices = SK.skewed_buy_prices([r.base_price for r in self.rungs], q, atr_1d, self.p0, self.flt.tick)
        for r, p in zip(self.rungs, prices):
            if r.state in (ARMED_BUY, CANCELLED):
                r.price, r.qty = p, floor_to(r.usdt / p, self.flt.step)
                check_order(r.qty, r.price, self.flt, f"rung {r.m} re-quote")
            elif r.state == HOLDING_LOT:
                r.sell_price = SK.sell_target(r.fill_price, r.delta, q, self.flt.tick)
        return q

    # ---- regime actions (executed at an open) ---------------------------------------------------------------------
    def cancel_buys(self, bar: int) -> None:
        """CANCEL_BUYS (DEFENSIVE_FREEZE): every armed buy is cancelled; resting sells stay."""
        for r in self.rungs:
            if r.state == ARMED_BUY:
                r.state, r.since = CANCELLED, bar
        self.frozen = True

    def rearm_buys(self, bar: int) -> None:
        """REARM_BUYS: every unfilled rung is armed again at its current quote; fills from bar + 1."""
        for r in self.rungs:
            if r.state == CANCELLED:
                r.state, r.since = ARMED_BUY, bar
        self.frozen = False

    def exit_all(self, bar: int, open_price: float, slip: float) -> ExitResult:
        """LIQUIDATE / unlock: one taker sell of all lot coin plus whole-step dust at Open x (1 - slip); all orders cancel."""
        self.bar = bar
        open_price, slip = float(open_price), float(slip)
        qty_lots = sum(r.lot_coin for r in self.held_rungs()) + sum(u.coin for u in self.held_upside())
        cost_lots = sum(r.lot_cost for r in self.held_rungs()) + sum(u.cost for u in self.held_upside())
        dq, dcost = self.dust.take(self.flt.step)
        qty, cost = qty_lots + dq, cost_lots + dcost
        px = open_price * (1 - slip)
        for r in self.rungs:
            r.lot_coin = r.lot_cost = 0.0
            r.state = CANCELLED
        for u in self.upside:
            if u.state == HOLDING_BASE:
                u.coin = u.cost = 0.0
                u.state = SOLD
        if qty > 0:
            f = FL.make_fill("sell", "taker", px, qty, self.cost_mult, key=("X", 0, bar))
            self.fees += f.fee
            self._book("X", 0, f, cost, exit_=True)
            proceeds = f.cash_delta
        else:
            proceeds = 0.0
        self.active = False
        return ExitResult(bar, qty, px, proceeds, cost, cost - proceeds)

    def end(self) -> float:
        """Organic sell-out end: cancel the remaining buys and return the cycle cash (to C_op in R3)."""
        if self.n_lots_held():
            raise RuntimeError("cannot end a cycle while lots are held")
        cash, self.cash = self.cash, 0.0
        for r in self.rungs:
            r.state = CANCELLED
        self.active = False
        return cash
