"""Pyramid grid R6 – engine core: trailing triggers, layer sizes, lot stack, base inventory, wallet, ledger.

State is forced ACTIVE (S1) in this section; locks (R7) and base/resets (R8) build on it.
The grid is a geometric lattice around P0, so the trailing triggers equal closed forms of the layer index p:
S = P0 / (1-M)^(p+1), B = P0 * (1-M)^(1-p). A fill moves p by one regardless of the (gap) fill price.
"""
from dataclasses import dataclass
from typing import Optional, Protocol

from .config import PyramidConfig
from .fills import Fill, Trigger, make_fill, slippage, walk_bar
from .grid_math import FILTERS, buy_schedule, build_plan, ceil_to, floor_to, sell_schedule
from .state_machine import S1, S2, S3


@dataclass(frozen=True)
class Intent:
    side: str
    price: float
    qty: float
    kind: str                      # grid | base | bulk
    key: object
    origin: object = None
    virtual: bool = False          # lock: crossing is queued, no cash or coin moves
    slip: float = 0.0              # bulk only


@dataclass(eq=False)
class Lot:
    key: object
    coin: float                    # net coin (buy fee already taken in coin)
    cost: float                    # cash paid
    p: int = 0                     # layer index after the buy: the lot sells when the engine is back at this p


@dataclass
class Skipped:
    """A level crossed during a lock."""
    price: float
    qty: float
    src: str                       # "lot" | "base"
    p_after: int
    lot: Optional[Lot] = None      # sells from a lot: the lot that would have been sold


MAX_R = 0.9


class PyramidGridEngine:
    def __init__(self, cfg: PyramidConfig, symbol: str, cash: float, base_coin: float = 0.0, base_cost: float = 0.0):
        self.cfg, self.symbol = cfg, symbol
        self.step, self.tick, self.min_notional = FILTERS[symbol]
        self.cash, self.base_coin, self.base_cost = cash, base_coin, base_cost
        self.capital = cash + base_cost
        self.wallet = 0.0
        self.realized = 0.0
        self.stack: list[Lot] = []
        self.p = 0
        self.n_fills = 0
        self.skipped_orders = 0
        self._skip_seen: set = set()
        self._sold_qty: dict = {}      # level -> coin sold from base at that level (rebuy size)
        self._sold_key: dict = {}      # level reached -> key of the sell that moved there
        self._bought_key: dict = {}
        self.sales: list = []              # realized PnL of every real sale, in order
        self.fees = 0.0                    # fees paid, in USDT (buy fee in coin valued at the fill price)
        self.state = S1
        self.r_clamped = self.dropped_queued = 0
        self.queue_buy: list[Skipped] = []
        self.queue_sell: list[Skipped] = []
        self._bulk: dict = {}          # side -> (components, trigger price) of the last bulk intent
        self.ctx = None                # (atr_1h, close, volume_1h) of the last closed bar
        self.hours = {S1: 0, S2: 0, S3: 0}
        self.lock_buy_activations = self.lock_sell_activations = 0
        self.virtual_crossings = self.bulk_orders = self.relocks_24h = 0
        self.bulk_slip_cost = 0.0
        self._last_unlock_t = None
        self.plan = None
        self.q_buy: list = []
        self.q_sell: list = []

    # ---- setup -------------------------------------------------------------------------------------
    def start_grid(self, p0: float, p_mid: float, natr_w: float, atr_4h: float) -> None:
        c = self.cfg
        if c.k / 2.0 * natr_w > MAX_R:                     # keep D = P_mid (1 - R) positive
            natr_w = MAX_R * 2.0 / c.k
            self.r_clamped += 1
        self.p0, self.p = p0, 0
        self.plan = build_plan(p0=p0, p_mid=p_mid, natr_w=natr_w, atr_4h=atr_4h, k=c.k, k_buy=c.k_buy, k_sell=c.k_sell,
                               inventory=self.base_coin, cash=self.cash, step=self.step, tick=self.tick,
                               min_notional=self.min_notional, m_min=c.m_min, c=c.c_atr)
        pl = self.plan
        self.m = pl.m
        self.q_buy = [floor_to(q, self.step) for _, q in buy_schedule(self.cash, p0, pl.m, pl.n_buy, c.k_buy)]
        self.q_sell = [floor_to(q, self.step) for _, q in sell_schedule(self.base_coin, p0, pl.m, pl.n_sell, c.k_sell)]
        if pl.buy_side_dropped:
            self.q_buy = []
        if pl.sell_side_dropped:
            self.q_sell = []

    def recenter(self, p0: float, p_mid: float, natr_w: float, atr_4h: float) -> None:
        """New grid from current cash and coin. No sale: open lots merge into base inventory at cost; queues are dropped."""
        for lot in self.stack:
            self.base_coin += lot.coin
            self.base_cost += lot.cost
        self.stack.clear()
        self.dropped_queued += len(self.queue_buy) + len(self.queue_sell)
        self.queue_buy.clear()
        self.queue_sell.clear()
        self._sold_qty.clear(); self._sold_key.clear(); self._bought_key.clear(); self._bulk.clear()
        self.state = S1
        self.start_grid(p0, p_mid, natr_w, atr_4h)

    # ---- levels ------------------------------------------------------------------------------------
    def s_level(self, p: Optional[int] = None) -> float:
        p = self.p if p is None else p
        return self.p0 / (1 - self.m) ** (p + 1)

    def b_level(self, p: Optional[int] = None) -> float:
        p = self.p if p is None else p
        return self.p0 * (1 - self.m) ** (1 - p)

    @property
    def coin(self) -> float:
        return self.base_coin + sum(l.coin for l in self.stack)

    @property
    def remaining_cost(self) -> float:
        return self.base_cost + sum(l.cost for l in self.stack)

    def _skip(self, side: str) -> None:
        sig = (side, self.p, self.n_fills)
        if sig not in self._skip_seen:
            self._skip_seen.add(sig)
            self.skipped_orders += 1

    # ---- helpers -----------------------------------------------------------------------------------
    def set_context(self, atr_1h: float, close: float, volume_1h: float) -> None:
        self.ctx = (float(atr_1h), float(close), float(volume_1h))

    def set_state(self, new: str, t: int = 0) -> None:
        old = self.state
        if new == old:
            return
        if old == S1 and self._last_unlock_t is not None and t - self._last_unlock_t <= 24:
            self.relocks_24h += 1
        if new == S2:
            self.lock_buy_activations += 1
        elif new == S3:
            self.lock_sell_activations += 1
        if new == S1:
            self._last_unlock_t = t
        self.state = new

    def _lot_at(self, p: int) -> Optional[Lot]:
        return next((l for l in reversed(self.stack) if l.p == p), None)

    def _slip(self, qty: float, price: float) -> float:
        atr, close, vol = self.ctx or (0.0, price, 1.0)
        return slippage(self.symbol, qty, atr, close, vol, self.cfg.cost_mult)

    def _buy_layer(self):
        p = self.p
        if p <= 0:
            j = 1 - p
            return (self.q_buy[j - 1], "lot") if j <= len(self.q_buy) else None
        return self._sold_qty.get(p, self.q_sell[p - 1] if p <= len(self.q_sell) else 0.0), "base"

    def _sell_layer(self, queued_base: float = 0.0):
        p = self.p
        if p < 0:
            lot = self._lot_at(p)
            return None if lot is None else (floor_to(lot.coin, self.step), "lot", lot)
        if p + 1 > len(self.q_sell):
            return None
        return min(self.q_sell[p], floor_to(max(self.base_coin - queued_base, 0.0), self.step)), "base", None

    # ---- intents -----------------------------------------------------------------------------------
    def buy_intent(self) -> Optional[Intent]:
        lay = self._buy_layer()
        if lay is None:
            return None
        qty, src = lay
        price = floor_to(round(self.b_level(), 10), self.tick)
        origin, key = self._sold_key.get(self.p), ("B", self.n_fills)
        if self.state == S2:
            return Intent("buy", price, qty, "grid", key, origin, virtual=True) if qty > 0 else None
        if self.queue_buy:
            comps = self.queue_buy + [Skipped(price, qty, src, self.p - 1)]
            total = sum(c.qty for c in comps)
            s = self._slip(total, price)
            fill_qty = floor_to(min(total, self.cash / (price * (1 + s))), self.step)
            if fill_qty <= 0 or fill_qty * price < self.min_notional:
                self._skip("buy")
                return None
            self._bulk["buy"] = (comps, price, total)
            return Intent("buy", price, fill_qty, "bulk", key, origin, slip=s)
        qty = min(qty, floor_to(self.cash / price, self.step)) if price > 0 else 0.0
        if qty <= 0 or qty * price < self.min_notional:
            self._skip("buy")
            return None
        return Intent("buy", price, qty, "grid", key, origin)

    def sell_intent(self) -> Optional[Intent]:
        queued_base = sum(c.qty for c in self.queue_sell if c.src == "base")
        lay = self._sell_layer(queued_base)
        if lay is None:
            return None
        qty, src, lot = lay
        price = ceil_to(round(self.s_level(), 10), self.tick)
        origin = lot.key if lot is not None else self._bought_key.get(self.p)
        key = ("S", self.n_fills)
        if self.state == S3:
            return Intent("sell", price, qty, "grid", key, origin, virtual=True) if qty > 0 else None
        if self.queue_sell:
            comps = self.queue_sell + [Skipped(price, qty, src, self.p + 1, lot)]
            total = sum(c.qty for c in comps)
            fill_qty = floor_to(total, self.step)
            if fill_qty <= 0 or fill_qty * price < self.min_notional:
                self._skip("sell")
                return None
            self._bulk["sell"] = (comps, price, total)
            return Intent("sell", price, fill_qty, "bulk", key, origin, slip=self._slip(fill_qty, price))
        if qty <= 0 and src == "base" and self.base_coin <= 0:
            return None                                    # nothing to sell (X = 0 or sub-grid): not a skipped order
        if qty <= 0 or qty * price < self.min_notional:
            self._skip("sell")
            return None
        return Intent("sell", price, qty, "grid", key, origin)

    def intents(self) -> tuple:
        return self.buy_intent(), self.sell_intent()

    # ---- fills -------------------------------------------------------------------------------------
    def apply(self, f: Fill) -> bool:
        """Apply one fill. Returns False for a virtual (locked) crossing, which moves p only."""
        if (f.side == "buy" and self.state == S2) or (f.side == "sell" and self.state == S3):
            self._apply_virtual(f)
            return False
        self.fees += f.fee * f.price if f.side == "buy" else f.fee
        if f.kind == "bulk":
            self._apply_bulk(f)
        elif f.side == "buy":
            self._apply_buy(f)
        else:
            self._apply_sell(f)
        self.n_fills += 1
        return True

    def _apply_virtual(self, f: Fill) -> None:
        self.virtual_crossings += 1
        if f.side == "buy":
            price = floor_to(round(self.b_level(), 10), self.tick)
            self.queue_buy.append(Skipped(price, f.qty, "lot" if self.p <= 0 else "base", self.p - 1))
            self.p -= 1
            self._bought_key[self.p] = f.key
        else:
            price = ceil_to(round(self.s_level(), 10), self.tick)
            lot = self._lot_at(self.p) if self.p < 0 else None
            self.queue_sell.append(Skipped(price, f.qty, "lot" if self.p < 0 else "base", self.p + 1, lot))
            self.p += 1
            self._sold_key[self.p] = f.key
        self.n_fills += 1

    def _reduce_lot(self, lot: Lot, qty: float, price: float) -> float:
        """Sell qty from a lot; return the cost sold. A remainder below minNotional merges into base at cost."""
        frac = min(1.0, qty / lot.coin) if lot.coin > 0 else 1.0
        cost_sold = lot.cost * frac
        if frac >= 1.0:
            self.stack.remove(lot)
        else:
            lot.coin -= qty
            lot.cost -= cost_sold
            if lot.coin * price < self.min_notional:
                self.base_coin += lot.coin
                self.base_cost += lot.cost
                self.stack.remove(lot)
        return cost_sold

    def _book_sale(self, f: Fill, cost_sold: float) -> None:
        realized = f.cash_delta - cost_sold
        self.sales.append(realized)
        self.cash += f.cash_delta
        self.realized += realized
        move = max(0.0, realized) * self.cfg.profit_to_wallet
        self.wallet += move
        self.cash -= move
        self.p += 1
        self._sold_key[self.p] = f.key

    def _apply_buy(self, f: Fill) -> None:
        cost = -f.cash_delta
        self.cash += f.cash_delta
        if self.p <= 0:
            self.stack.append(Lot(f.key, f.coin_delta, cost, self.p - 1))
        else:
            self.base_coin += f.coin_delta
            self.base_cost += cost
            self._sold_qty.pop(self.p, None)
        self.p -= 1
        self._bought_key[self.p] = f.key

    def _apply_sell(self, f: Fill) -> None:
        if self.p < 0:
            cost_sold = self._reduce_lot(self._lot_at(self.p), f.qty, f.price)
        else:
            avg = self.base_cost / self.base_coin if self.base_coin > 0 else 0.0
            cost_sold = f.qty * avg
            self.base_coin -= f.qty
            self.base_cost -= cost_sold
            self._sold_qty[self.p + 1] = f.qty
        self._book_sale(f, cost_sold)

    def _apply_bulk(self, f: Fill) -> None:
        comps, trig, total = self._bulk.pop(f.side)
        scale = f.qty / total
        self.bulk_orders += 1
        self.bulk_slip_cost += abs(f.price - trig) * f.qty
        if f.side == "buy":
            self.cash += f.cash_delta
            for i, c in enumerate(comps):
                share = c.qty * scale / f.qty
                coin, cost = f.coin_delta * share, -f.cash_delta * share
                if c.src == "lot":
                    self.stack.append(Lot((f.key, i), coin, cost, c.p_after))
                else:
                    self.base_coin += coin
                    self.base_cost += cost
                    self._sold_qty.pop(c.p_after + 1, None)
            self.p -= 1
            self._bought_key[self.p] = f.key
            self.queue_buy.clear()
            return
        avg = self.base_cost / self.base_coin if self.base_coin > 0 else 0.0
        cost_sold = 0.0
        for c in comps:
            q = c.qty * scale
            if c.src == "lot":
                if c.lot is not None and any(l is c.lot for l in self.stack):
                    cost_sold += self._reduce_lot(c.lot, q, f.price)
            else:
                cost_sold += q * avg
                self.base_coin -= q
                self.base_cost -= q * avg
                self._sold_qty[c.p_after] = q
        self._book_sale(f, cost_sold)
        self.queue_sell.clear()

    def liquidate(self, price: float, include_base: bool) -> float:
        """Trend exit: sell all lots (and the base when include_base) at the close with the bulk slippage and taker fee.
        A remainder below one step stays in base inventory. Returns the coin sold (0 if the order is below minNotional)."""
        lots_coin, lots_cost = sum(l.coin for l in self.stack), sum(l.cost for l in self.stack)
        pool, cost = lots_coin + (self.base_coin if include_base else 0.0), lots_cost + (self.base_cost if include_base else 0.0)
        q = floor_to(pool, self.step)
        if q <= 0 or q * price < self.min_notional:
            return 0.0
        f = make_fill("sell", "bulk", price * (1 - self._slip(q, price)), q, self.cfg.cost_mult)
        cost_sold = cost * q / pool
        if include_base:
            self.base_coin, self.base_cost = pool - q, cost - cost_sold
        else:
            self.base_coin += pool - q
            self.base_cost += cost - cost_sold
        self.stack.clear()
        realized = f.cash_delta - cost_sold
        self.sales.append(realized)
        self.realized += realized
        self.fees += f.fee
        self.bulk_orders += 1
        self.bulk_slip_cost += abs(price - f.price) * q
        self.cash += f.cash_delta
        move = max(0.0, realized) * self.cfg.profit_to_wallet
        self.wallet += move
        self.cash -= move
        self.n_fills += 1
        return q

    # ---- ledger ------------------------------------------------------------------------------------
    def equity(self, close: float) -> float:
        return self.cash + self.wallet + self.coin * close

    def cashflow_gap(self, close: float) -> float:
        """equity - capital - (sum realized + coin*close - cost of remaining coin). Must be 0."""
        return self.equity(close) - self.capital - (self.realized + self.coin * close - self.remaining_cost)


class IPyramidIO(Protocol):
    def run_bar(self, engine: PyramidGridEngine, o: float, h: float, l: float, c: float) -> list: ...


class BacktestPyramidIO:
    """Turns engine intents into fills with fills.walk_bar, inside the next bar."""

    def __init__(self, adverse: bool = False, cost_mult: float = 1.0, delta: float = 0.0003):
        self.adverse, self.cost_mult, self.delta = adverse, cost_mult, delta

    @staticmethod
    def _trig(i: Optional[Intent]) -> Optional[Trigger]:
        return None if i is None else Trigger(i.price, i.qty, i.key, i.origin, i.kind == "bulk", i.slip)

    def run_bar(self, engine, o, h, l, c) -> list:
        b, s = engine.intents()
        d = self.delta
        if (b is None or (o > b.price and l > b.price * (1 - d))) and (s is None or (o < s.price and h < s.price * (1 + d))):
            return []                                    # no trigger reachable: skip the walk (speed)
        applied, real = [0], []

        def triggers(fills):
            while applied[0] < len(fills):
                if engine.apply(fills[applied[0]]):
                    real.append(fills[applied[0]])
                applied[0] += 1
            return tuple(self._trig(i) for i in engine.intents())

        fills = walk_bar(o, h, l, c, triggers, adverse=self.adverse, cost_mult=self.cost_mult, delta=d)
        triggers(fills)
        return real
