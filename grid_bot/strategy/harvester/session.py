"""Harvester R5 – cycle runner: WAIT <-> ACTIVE, base purchase at open_{t+1}, sell-out, reserve roll, re-anchor (up only).

WAIT: 100% USDT. At a 1h close t (indicators warmed up, t >= scoring start) with entry_min <= D_ATR <= entry_max, the base X_init
is bought at open_{t+1} as a taker order: price = open x (1 + S_total), S_total = half spread + alpha ATR_1m / C + eta ATR_1m / C
x sqrt(Q / V_1m) with ATR_1m = ATR_1h(t) / sqrt(60), V_1m = Volume_1h(t) / 60 (base coin), all x cost_mult; taker fee in coin.
P0 = that fill price. The ladder is built from P0 and the cycle's operating capital; its orders fill from bar t + 2.
ACTIVE: the engine trades every bar. At a close where no base lot and no rung lot is held (dust below minNotional ignored), the
armed buys are cancelled, the reserve rolls into operating cash and the coin returns to WAIT. A cycle never re-anchors while a
lot is held, however far below the floor price is.
"""
import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd

import grid_bot.strategy.pyramid.fills as FL
from grid_bot.strategy.pyramid.grid_math import floor_to

from . import filters as F
from .config import HarvesterConfig
from .engine import HarvesterEngine
from .indicators21 import indicators_for
from .ladder import build

WAIT, ACTIVE = 0, 1
HALF_SPREAD = {"BTCUSDT": 0.00015, "ETHUSDT": 0.00015, "BNBUSDT": 0.0002}   # manual 7.2; other coins: mid-cap value below
HALF_SPREAD_DEFAULT = 0.0003


def taker_slippage(symbol: str, qty: float, atr_1h: float, close: float, volume_1h: float, cost_mult: float = 1.0) -> float:
    """3-term slippage of the manual (7.2) for a taker order of qty coin."""
    ratio = (atr_1h / math.sqrt(60)) / close if close > 0 and atr_1h == atr_1h else 0.0
    v_1m = volume_1h / 60
    impact = FL.ETA * ratio * math.sqrt(qty / v_1m) if v_1m > 0 else 0.0
    return (HALF_SPREAD.get(symbol, HALF_SPREAD_DEFAULT) + FL.ALPHA * ratio + impact) * cost_mult


@dataclass
class Telemetry:
    phase: np.ndarray
    operating_equity: np.ndarray      # cash + reserve + coin x close
    wallet: np.ndarray
    combined_equity: np.ndarray
    inflow: np.ndarray                # wallet inflow booked in the bar
    coin: np.ndarray
    p0: np.ndarray                    # anchor of the active cycle (NaN in WAIT)


@dataclass
class HarvesterSession:
    cfg: HarvesterConfig
    flt: Optional[F.Filters] = None
    engine: HarvesterEngine = field(init=False)
    phase: int = WAIT
    pending_entry: Optional[int] = None    # bar t of the qualifying close
    p0: float = float("nan")
    cycles: int = 0
    sellouts: int = 0
    entry_cost: float = 0.0                # fees + slippage of base purchases, USDT
    hours: dict = field(default_factory=lambda: {"WAIT": 0, "ACTIVE": 0, "BELOW_FLOOR": 0})
    events: list = field(default_factory=list)

    def __post_init__(self):
        self.flt = self.flt or F.get(self.cfg.symbol, self.cfg.period)
        self.engine = HarvesterEngine(self.cfg, cash=self.cfg.capital, flt=self.flt)

    def operating_capital(self) -> float:
        return self.engine.cash + self.engine.reserve

    def _enter(self, t: int, o: float, atr_1h: float, vol_1h: float, close_t: float) -> None:
        e, cfg = self.engine, self.cfg
        c_op = self.operating_capital()
        x_usdt = cfg.tier.x_init * c_op
        s = taker_slippage(cfg.symbol, x_usdt / o, atr_1h, close_t, vol_1h, cfg.cost_mult)
        px = o * (1 + s)
        qty = floor_to(x_usdt / px, self.flt.step)
        fill = FL.make_fill("buy", "taker", px, qty, cfg.cost_mult)
        e.cash += e.reserve                    # the reserve is already rolled at the sell-out; kept here for the first cycle (0)
        e.reserve = 0.0
        lad = build(cfg, px, operating=c_op, flt=self.flt)
        e.open_cycle(lad, fill, t)
        self.p0, self.phase = px, ACTIVE
        self.cycles += 1
        self.entry_cost += qty * (px - o) + fill.fee * px
        self.events.append((t, "ENTER", px, c_op))

    def _sellout(self, t: int) -> None:
        e = self.engine
        e.cancel_buys()
        e.cash += e.reserve                    # reserve roll: next cycle's operating capital
        e.reserve = 0.0
        self.phase, self.p0 = WAIT, float("nan")
        self.sellouts += 1
        self.events.append((t, "SELLOUT", e.cash))

    def step(self, t: int, o: float, h: float, l: float, c: float, d_atr: float, atr_1h: float, vol_1h: float,
             scored: bool, prev: tuple, vwap: float = float("nan")) -> None:
        """Bar t: pending entry at the open, trading, then the decision at the close (applies from bar t + 1)."""
        e, cfg = self.engine, self.cfg
        if self.pending_entry is not None:
            pt, p_atr, p_vol, p_close = prev
            self._enter(t, o, p_atr, p_vol, p_close)
            self.pending_entry = None
        e.run_bar(t, o, h, l, c)
        if self.phase == ACTIVE:
            self.hours["ACTIVE"] += 1
            if c < self.p0 * cfg.tier.floor:
                self.hours["BELOW_FLOOR"] += 1
            if e.lots_held() == 0 and not e.dust.blocks_sellout(c, self.flt.min_notional):
                self._sellout(t)
            else:
                e.update_recycler(t, c, d_atr, vwap)
        else:
            self.hours["WAIT"] += 1
        if self.phase == WAIT and scored and d_atr == d_atr and cfg.entry_min <= d_atr <= cfg.entry_max:
            self.pending_entry = t


def run(df: pd.DataFrame, cfg: HarvesterConfig, start_time=None, flt: Optional[F.Filters] = None, ind: Optional[pd.DataFrame] = None) -> dict:
    """Continuous run of one coin. Bars before start_time (and before the indicators exist) only warm up D_ATR."""
    df = df.sort_values("Time").reset_index(drop=True)
    ind = indicators_for(cfg, df) if ind is None else ind
    d_atr = ind["d_atr"].to_numpy(float)
    atr_1h = ind["atr_1h"].to_numpy(float)
    vwap = ind["vwap_168"].to_numpy(float) if "vwap_168" in ind else np.full(len(ind), np.nan)
    o, h, l, c, v = (df[x].to_numpy(float) for x in ("Open", "High", "Low", "Close", "Volume"))
    times = df["Time"].to_numpy()
    start = 0 if start_time is None else int(np.searchsorted(times, np.datetime64(pd.Timestamp(start_time))))
    s = HarvesterSession(cfg, flt)
    n = len(df)
    tel = Telemetry(np.full(n, -1, np.int8), np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan), np.zeros(n), np.zeros(n), np.full(n, np.nan))
    e = s.engine
    for t in range(n):
        w0 = e.wallet
        prev = (t - 1, float(atr_1h[t - 1]), float(v[t - 1]), float(c[t - 1])) if t > 0 else None
        s.step(t, float(o[t]), float(h[t]), float(l[t]), float(c[t]), float(d_atr[t]), float(atr_1h[t]), float(v[t]), t >= start, prev, float(vwap[t]))
        coin = e.coin_held()
        tel.phase[t] = s.phase
        tel.operating_equity[t] = e.cash + e.reserve + coin * c[t]
        tel.wallet[t] = e.wallet
        tel.combined_equity[t] = tel.operating_equity[t] + e.wallet
        tel.inflow[t] = e.wallet - w0
        tel.coin[t] = coin
        tel.p0[t] = s.p0
    return {"session": s, "engine": e, "telemetry": tel, "times": times, "start": start, "config_hash": cfg.hash(),
            "cashflow_gap": e.cashflow_gap(cfg.capital, float(c[-1])), "close": c}
