"""Pyramid grid R6 – engine core: trailing triggers, layer sizes, lot stack, base inventory, wallet, ledger.

State is forced ACTIVE (S1) in this section; locks (R7) and base/resets (R8) build on it.
The grid is a geometric lattice around P0, so the trailing triggers equal closed forms of the layer index p:
S = P0 / (1-M)^(p+1), B = P0 * (1-M)^(1-p). A fill moves p by one regardless of the (gap) fill price.
"""
from dataclasses import dataclass
from typing import Optional, Protocol

import numpy as np
import pandas as pd

from .config import PyramidConfig
from .fills import Fill, Trigger, walk_bar
from .grid_math import FILTERS, buy_schedule, build_plan, ceil_to, floor_to, sell_schedule
from .indicators import compute_indicators, vwap


@dataclass(frozen=True)
class Intent:
    side: str
    price: float
    qty: float
    kind: str                      # grid | base | bulk
    key: object
    origin: object = None


@dataclass
class Lot:
    key: object
    coin: float                    # net coin (buy fee already taken in coin)
    cost: float                    # cash paid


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
        self.plan = None
        self.q_buy: list = []
        self.q_sell: list = []

    # ---- setup -------------------------------------------------------------------------------------
    def start_grid(self, p0: float, p_mid: float, natr_w: float, atr_4h: float) -> None:
        c = self.cfg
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

    # ---- intents -----------------------------------------------------------------------------------
    def buy_intent(self) -> Optional[Intent]:
        p = self.p
        if p <= 0:
            j = 1 - p
            if j > len(self.q_buy):
                return None
            qty, origin = self.q_buy[j - 1], self._sold_key.get(p)
        else:
            qty = self._sold_qty.get(p, self.q_sell[p - 1] if p <= len(self.q_sell) else 0.0)
            origin = self._sold_key.get(p)
        price = floor_to(round(self.b_level(), 10), self.tick)
        qty = min(qty, floor_to(self.cash / price, self.step)) if price > 0 else 0.0
        if qty <= 0 or qty * price < self.min_notional:
            self._skip("buy")
            return None
        return Intent("buy", price, qty, "grid", ("B", self.n_fills), origin)

    def sell_intent(self) -> Optional[Intent]:
        p = self.p
        if p < 0:
            if not self.stack:
                return None
            lot = self.stack[-1]
            qty, origin = floor_to(lot.coin, self.step), lot.key
        else:
            if p + 1 > len(self.q_sell):
                return None
            qty = min(self.q_sell[p], floor_to(self.base_coin, self.step))
            origin = self._bought_key.get(p)
        price = ceil_to(round(self.s_level(), 10), self.tick)
        if qty <= 0 or qty * price < self.min_notional:
            self._skip("sell")
            return None
        return Intent("sell", price, qty, "grid", ("S", self.n_fills), origin)

    def intents(self) -> tuple:
        return self.buy_intent(), self.sell_intent()

    # ---- fills -------------------------------------------------------------------------------------
    def apply(self, f: Fill) -> None:
        if f.side == "buy":
            cost = -f.cash_delta
            self.cash += f.cash_delta
            if self.p <= 0:
                self.stack.append(Lot(f.key, f.coin_delta, cost))
            else:
                self.base_coin += f.coin_delta
                self.base_cost += cost
                self._sold_qty.pop(self.p, None)
            self.p -= 1
            self._bought_key[self.p] = f.key
        else:
            self.cash += f.cash_delta
            if self.p < 0:
                lot = self.stack[-1]
                frac = min(1.0, f.qty / lot.coin) if lot.coin > 0 else 1.0
                cost_sold = lot.cost * frac
                if frac >= 1.0:
                    self.stack.pop()
                else:
                    lot.coin -= f.qty
                    lot.cost -= cost_sold
                    if lot.coin * f.price < self.min_notional:  # dust cannot be sold alone: merge into base at cost
                        self.base_coin += lot.coin
                        self.base_cost += lot.cost
                        self.stack.pop()
            else:
                avg = self.base_cost / self.base_coin if self.base_coin > 0 else 0.0
                cost_sold = f.qty * avg
                self.base_coin -= f.qty
                self.base_cost -= cost_sold
                self._sold_qty[self.p + 1] = f.qty
            realized = f.cash_delta - cost_sold
            self.realized += realized
            move = max(0.0, realized)
            self.wallet += move
            self.cash -= move
            self.p += 1
            self._sold_key[self.p] = f.key
        self.n_fills += 1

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
        return None if i is None else Trigger(i.price, i.qty, i.key, i.origin)

    def run_bar(self, engine, o, h, l, c) -> list:
        b, s = engine.intents()
        d = self.delta
        if (b is None or (o > b.price and l > b.price * (1 - d))) and (s is None or (o < s.price and h < s.price * (1 + d))):
            return []                                    # no trigger reachable: skip the walk (speed)
        applied = [0]

        def triggers(fills):
            while applied[0] < len(fills):
                engine.apply(fills[applied[0]])
                applied[0] += 1
            return tuple(self._trig(i) for i in engine.intents())

        fills = walk_bar(o, h, l, c, triggers, adverse=self.adverse, cost_mult=self.cost_mult, delta=d)
        triggers(fills)
        return fills


def run_backtest(df: pd.DataFrame, cfg: PyramidConfig, symbol: str, io: Optional[IPyramidIO] = None) -> dict:
    """In-memory run, state forced ACTIVE. Start at the first bar with all indicators; P0 = close.

    Provisional base position (replaced by R8's S0): X share of capital bought at the start close, taker fee in coin.
    """
    df = df.sort_values("Time").reset_index(drop=True)
    ind = compute_indicators(df)
    pm = vwap(df.set_index("Time"), cfg.w).to_numpy()
    natr, atr4 = ind["natr_w"].to_numpy(), ind["atr_4h"].to_numpy()
    o, h, l, c = (df[x].to_numpy(float) for x in ("Open", "High", "Low", "Close"))
    ok = ~(np.isnan(pm) | np.isnan(natr) | np.isnan(atr4))
    if not ok.any():
        raise ValueError("no bar with complete indicators")
    i0 = int(np.argmax(ok))
    io = io or BacktestPyramidIO(cfg.adverse_path, cfg.cost_mult, cfg.delta)
    spend = cfg.capital * cfg.x
    fee = cfg.taker_fee * cfg.cost_mult
    eng = PyramidGridEngine(cfg, symbol, cash=cfg.capital - spend, base_coin=float(spend / c[i0] * (1 - fee)), base_cost=spend)
    eng.start_grid(float(c[i0]), float(pm[i0]), float(natr[i0]), float(atr4[i0]))
    equity = np.full(len(df), np.nan)
    equity[i0] = eng.equity(c[i0])
    fills: list = []
    for t in range(i0 + 1, len(df)):
        fills.extend(io.run_bar(eng, float(o[t]), float(h[t]), float(l[t]), float(c[t])))
        equity[t] = eng.equity(c[t])
    return {"engine": eng, "fills": fills, "equity": equity, "start": i0, "config_hash": cfg.hash(),
            "cashflow_gap": eng.cashflow_gap(c[-1])}
