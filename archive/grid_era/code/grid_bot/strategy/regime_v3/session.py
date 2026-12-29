"""Regime v3.0 R3 – core spot session: MacroRegimeController (R1) + GridCycle (R2) + Ledger (R3), hourly, continuous.

Order inside bar t (manual §6.2):
1. Open_t: queued taker actions (exit: LIQUIDATE or sinking-fund unlock; then CANCEL_BUYS / REARM_BUYS; then START_CYCLE),
   then the alpha pod (R4: funding, gap stop, queued entry) and other `on_open` hooks.
2. Intra-bar: LIFO fills (each profitable close is split at once), hourly Earn accrual on idle C_op, then the pod's intra-bar
   stop / liquidation check and other `on_intra` hooks.
3. Close_t: organic sell-out -> month-end Earn settlement -> 23:00 UTC regime evaluation -> sinking-fund check (queues an
   unlock for Open_{t+1}) -> skew re-quote -> pod (4h Chandelier ratchet, 23:00 breakout signal) and other `on_close` hooks
   -> telemetry.
The pod is wired when `cfg.alpha_enabled` (it then needs perp klines and perp filters, D6 / user rule); otherwise it is absent.
Taker slippage: `harvester.session.taker_slippage` on the queuing bar's ATR_1h, Close, Volume (x cost_mult).
"""
from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

import grid_bot.strategy.pyramid.fills as FL
from grid_bot.strategy.harvester import filters as F
from grid_bot.strategy.harvester.indicators21 import vwap_typ_quote
from grid_bot.strategy.harvester.session import taker_slippage
from grid_bot.strategy.pyramid.indicators import atr_series

from . import config as C
from .alpha_pod import AlphaPod, PerpFilters
from .config import RegimeV3Config
from .cycle import CloseRec, GridCycle
from .ledger import Ledger
from .ladder import c_alloc
from .regime import CANCEL_BUYS, LIQUIDATE, REARM_BUYS, START_CYCLE, MacroRegimeController, daily_frame
from .sinkfund import l_rem, unlock_fires


def hourly_frame(h: pd.DataFrame, daily: pd.DataFrame) -> pd.DataFrame:
    """Hourly VWAP7d (v2.1), ATR_1d visible at each hourly close (latest complete day), D_ATR_1d, ATR_1h."""
    t = pd.DatetimeIndex(h["Time"])
    vw = vwap_typ_quote(h, C.VWAP_7D_HOURS).to_numpy()
    s = pd.Series(daily["atr_1d"].to_numpy(), index=pd.DatetimeIndex(daily["eval_time"]))
    a1d = s.reindex(s.index.union(t)).ffill().reindex(t).to_numpy()
    out = pd.DataFrame({"vwap_7d": vw, "atr_1d": a1d, "atr_1h": atr_series(h)}, index=t)
    out["d_atr_1d"] = (h["Close"].to_numpy(float) - vw) / a1d
    return out


@dataclass
class Event:
    i: int
    time: pd.Timestamp
    kind: str
    data: Dict


class RegimeV3Session:
    def __init__(self, cfg: RegimeV3Config, flt: Optional[F.Filters] = None, hooks=(), perp_flt: Optional[PerpFilters] = None):
        self.cfg = cfg
        self.perp_flt = perp_flt
        self.pod: Optional[AlphaPod] = None
        self.flt = flt or F.get(cfg.symbol, cfg.period)
        self.ledger = Ledger(cfg.capital, cfg.alpha_enabled)
        self.ctl = MacroRegimeController()
        self.cycle = GridCycle(self.flt, cost_mult=cfg.cost_mult, listener=self._on_close_rec)
        self.hooks = list(hooks)
        self.pending_unlock = False
        self.coin_in_done = 0.0
        self.coin_out_done = 0.0
        self.earn_month = None
        self.events: List[Event] = []
        self.rows: List[dict] = []
        self.i = -1

    # ---- data ---------------------------------------------------------------------------------------------------------
    def prepare(self, df_1h: pd.DataFrame, score_from: Optional[pd.Timestamp] = None, perp: Optional[pd.DataFrame] = None,
                funding: Optional[pd.DataFrame] = None) -> range:
        if self.cfg.alpha_enabled and (perp is None or self.perp_flt is None):
            raise ValueError("alpha_enabled=True needs perp klines and perp filters (D6); use alpha_enabled=False for spot-only data")
        h = df_1h.sort_values("Time").reset_index(drop=True)
        self.daily = daily_frame(h)
        self.daily_rows = self.daily.to_dict("index")
        hf = hourly_frame(h, self.daily)
        self.time = pd.DatetimeIndex(h["Time"])
        self.o, self.h, self.l, self.c = (np.array(h[k], dtype=float) for k in ("Open", "High", "Low", "Close"))   # own copies
        self.vol = np.array(h["Volume"], dtype=float)
        self.atr_1h, self.atr_1d, self.dah = (np.array(hf[k], dtype=float) for k in ("atr_1h", "atr_1d", "d_atr_1d"))
        self.n = len(h)
        i0 = 0 if score_from is None else int(np.searchsorted(self.time.values, np.datetime64(score_from)))
        self.i0 = i0
        if self.cfg.alpha_enabled:
            self.pod = AlphaPod(self.perp_flt, self.cfg.symbol, self.cfg.cost_mult)
            self.pod.prepare(self.time, perp, funding)
        return range(i0, self.n)

    def run(self, df_1h: pd.DataFrame, score_from: Optional[pd.Timestamp] = None, perp: Optional[pd.DataFrame] = None,
            funding: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        for i in self.prepare(df_1h, score_from, perp, funding):
            self.step(i)
        return self.telemetry()

    def telemetry(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows)

    # ---- one bar ------------------------------------------------------------------------------------------------------
    def step(self, i: int) -> dict:
        self.i = i
        hooks = ([self.pod] if self.pod is not None else []) + self.hooks
        self._open(i)
        for hk in hooks:
            if hasattr(hk, "on_open"):
                hk.on_open(self, i)
        idle = self._intra(i)
        for hk in hooks:
            if hasattr(hk, "on_intra"):
                hk.on_intra(self, i)
        self._close(i)
        for hk in hooks:
            if hasattr(hk, "on_close"):
                hk.on_close(self, i)
        row = self._row(i, idle)
        self.rows.append(row)
        return row

    def _prev(self, i: int) -> int:
        return i - 1 if i > 0 else i

    def _slip(self, qty: float, j: int) -> float:
        return taker_slippage(self.cfg.symbol, qty, self.atr_1h[j], self.c[j], self.vol[j], self.cfg.cost_mult)

    def _cash(self) -> float:
        return self.cycle.cash if self.cycle.active else 0.0

    def i_op(self, mark: float) -> float:
        return self.ledger.i_op(self._cash(), self.cycle.coin_held(), mark)

    def _open(self, i: int) -> None:
        t, o = self.time[i], self.o[i]
        if self.earn_month is not None and t.to_period("M") != self.earn_month and self.ledger.earn_accrued > 0:
            self.ledger.settle_earn(self.i_op(o))                  # fallback: the month's last 23:00 bar was missing
            self.earn_month = None
        due = self.ctl.due(t)
        actions = [a for d in due for a in d.actions]
        if self.cycle.active and (LIQUIDATE in actions or self.pending_unlock):
            kind = "bear" if LIQUIDATE in actions else "unlock"
            self._exit(i, kind)
            if kind == "unlock":
                self.ctl.cycle_closed()
        self.pending_unlock = False
        if self.cycle.active and CANCEL_BUYS in actions:
            self.cycle.cancel_buys(i)
        if self.cycle.active and REARM_BUYS in actions:
            self.cycle.rearm_buys(i)
        for d in due:
            if START_CYCLE in d.actions:
                self._start(i, d)

    def _start(self, i: int, d) -> None:
        if self.cycle.active:
            raise RuntimeError("START_CYCLE while a cycle is active")
        row = self.daily_rows[d.day]
        c_op_start = self.ledger.c_op()
        alloc = c_alloc(row["mayer_mu"], c_op_start)
        o = self.o[i]
        slip = self._slip(C.X_INIT_SHARE * alloc / o, self._prev(i))
        self.coin_in_done += self.cycle.coin_in
        self.coin_out_done += self.cycle.coin_out
        fill = self.cycle.start(i, o, slip, row["mayer_mu"], c_op_start, row["atr_1d"], row["close"])
        self.ledger.fund_cycle(self.cycle.alloc)
        self.events.append(Event(i, self.time[i], "start", {"c_op_start": c_op_start, "alloc": self.cycle.alloc, "p0": self.cycle.p0,
                                                             "slip": slip, "mu": row["mayer_mu"], "base_qty": fill.qty}))

    def _exit(self, i: int, kind: str) -> None:
        cy, lg = self.cycle, self.ledger
        qty = sum(r.lot_coin for r in cy.held_rungs()) + sum(u.coin for u in cy.held_upside())
        slip = self._slip(qty, self._prev(i))
        c_op_before, r_op_before = lg.c_op(cy.cash), lg.r_op
        w_before, v_before = lg.w_cf, lg.v_alpha
        res = cy.exit_all(i, self.o[i], slip)
        realized = sum(r.realized for r in cy.pop_closes() if r.kind == "exit")
        cash = cy.end()
        lg.settle_exit(cash, res.loss, kind, realized)
        self.events.append(Event(i, self.time[i], kind, {"c_op_before": c_op_before, "r_op_before": r_op_before, "s_exit": res.proceeds,
                                                         "cost": res.cost, "loss": res.loss, "c_op_after": lg.c_op(),
                                                         "w_before": w_before, "v_before": v_before, "slip": slip,
                                                         "w_after": lg.w_cf, "v_after": lg.v_alpha, "r_op_after": lg.r_op}))

    def _on_close_rec(self, rec: CloseRec) -> None:
        self.ledger.book_close(rec.realized, self.i_op(rec.price))

    def _intra(self, i: int) -> float:
        if self.cycle.active:
            self.cycle.on_bar(i, self.o[i], self.h[i], self.l[i], self.c[i])
            self.cycle.pop_closes()
        idle = self.ledger.c_op(self._cash()) - (self.cycle.armed_notional() if self.cycle.active else 0.0)
        self.ledger.accrue(idle, self.cfg.r_earn)
        self.earn_month = self.time[i].to_period("M")
        return idle

    def _close(self, i: int) -> None:
        t, c = self.time[i], self.c[i]
        cy, lg = self.cycle, self.ledger
        if cy.active and cy.sold_out:
            lg.settle_sellout(cy.end())
            self.ctl.cycle_closed()
            self.events.append(Event(i, t, "sellout", {"c_op_after": lg.c_op()}))
        if (t + pd.Timedelta(hours=1)).month != t.month or i == self.n - 1:
            lg.settle_earn(self.i_op(c))
            self.earn_month = None
        if t.hour == C.EVAL_HOUR_UTC:
            d = self.ctl.on_bar_close(t, self.daily_rows.get(t.normalize()))
            if d is not None and d.actions:
                self.events.append(Event(i, t, "decision", {"state": d.state, "actions": d.actions}))
        if cy.active and not any(LIQUIDATE in d.actions for d in self.ctl.pending):
            lots_q = sum(r.lot_coin for r in cy.held_rungs()) + sum(u.coin for u in cy.held_upside())
            lots_c = sum(r.lot_cost for r in cy.held_rungs()) + sum(u.cost for u in cy.held_upside())
            loss = l_rem(lots_c, lots_q, c, FL.TAKER_FEE * self.cfg.cost_mult, self._slip(lots_q, i))
            n_down = len(cy.held_rungs())                          # O1: only downside rungs gate the unlock
            if unlock_fires(self.dah[i], n_down, loss, lg.r_op):
                self.pending_unlock = True
                self.events.append(Event(i, t, "unlock_queued", {"l_rem": loss, "r_op": lg.r_op, "n_downside": n_down,
                                                                 "n_lots": cy.n_lots_held(), "q_lots": lots_q}))
        if cy.active and self.atr_1d[i] == self.atr_1d[i]:
            cy.on_close(i, self.atr_1d[i], c)

    def _row(self, i: int, idle: float) -> dict:
        cy, lg, c = self.cycle, self.ledger, self.c[i]
        cash, coin, cost = self._cash(), cy.coin_held(), cy.cost_held()
        c_op = lg.c_op(cash)
        prev_w = self.rows[-1]["w_cf"] if self.rows else 0.0
        prev_v = self.rows[-1]["v_alpha"] if self.rows else 0.0
        a_eq = self.pod.equity(lg, i) if self.pod is not None else lg.v_alpha
        core = c_op + lg.r_op + lg.w_cf + coin * c
        return {"time": self.time[i], "state": self.ctl.state, "active": cy.active, "frozen": cy.active and cy.frozen,
                "c_op": c_op, "r_op": lg.r_op, "w_cf": lg.w_cf, "v_alpha": lg.v_alpha, "coin": coin, "close": c,
                "cost_held": cost, "armed": cy.armed_notional() if cy.active else 0.0, "idle": idle,
                "equity_core": core, "alpha_equity": a_eq, "combined_equity": core + a_eq,
                "alpha_open": self.pod is not None and self.pod.pos is not None, "i_op": (c_op + lg.r_op + coin * c) / lg.c0,
                "inflow": lg.w_cf - prev_w, "v_change": lg.v_alpha - prev_v, "earn_accrued": lg.earn_accrued,
                "book_gap": lg.book_gap(cash, cost),
                "coin_gap": self.coin_in_done + cy.coin_in - self.coin_out_done - cy.coin_out - coin}
