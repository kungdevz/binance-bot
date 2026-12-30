"""Trend v1 T3 – causal hourly session for one coin or a shared-cash portfolio (spec sections 4-5).

Per bar t, in this order:
  1. gap exits (Open_t <= P_stop) on positions held from earlier bars, in config symbol order (credit C_op, +3R sweep);
  2. queued 00:00 entries for flat symbols, in config symbol order, sized on E_op marked at Open_t and the remaining C_op;
  3. intra-bar stop test (Low_t <= P_stop) on every long position, new ones included; peak update;
  4. Earn accrual on C_op;
  5. at Close_t: month-end Earn settlement; on the 23:00 bar of a complete UTC day: stop ratchet on long positions and a
     queued entry for flat symbols with entry_signal (executed at the next 00:00 bar only).
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from . import config as C
from .indicators import daily_table
from .ledger import Ledger
from .position import LONG_TREND, Position
from .sizing import size_entry

TOL = 1e-9


def align_frames(frames: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
    """Keep only the bars (by Time) that every symbol has; sorted, index reset."""
    common = None
    for df in frames.values():
        t = pd.Index(df["Time"])
        common = t if common is None else common.intersection(t)
    return {s: df[df["Time"].isin(common)].sort_values("Time").reset_index(drop=True) for s, df in frames.items()}


@dataclass
class RunResult:
    config_hash: str
    symbols: tuple
    capital: float
    cost_mult: float
    r_earn: float
    tel: pd.DataFrame
    trades: List[Tuple[str, object]]            # (symbol, ClosedTrade) in close order
    events: List[dict]
    skips: Dict[str, int]
    errors: List[str]
    ledger: Ledger = field(repr=False, default=None)
    rejects: Dict[str, int] = field(default_factory=dict)      # breadth mode: slot_full / heat_full counts


class TrendV1Session:
    def __init__(self, cfg: C.TrendV1Config, filters: Optional[dict] = None, slip_mult: Optional[Dict[str, float]] = None):
        """`slip_mult` {symbol: factor} scales the slippage of single coins (validation overlay V2; not part of the config hash)."""
        self.cfg = cfg
        self.slips = {s: cfg.slippage * float((slip_mult or {}).get(s, 1.0)) for s in cfg.symbols}
        self.filters = filters or {s: C.exchange_filters(s, cfg.period) for s in cfg.symbols}

    def run(self, frames: Dict[str, pd.DataFrame], daily: Optional[Dict[str, pd.DataFrame]] = None) -> RunResult:
        cfg, syms = self.cfg, self.cfg.symbols
        if set(frames) != set(syms):
            raise ValueError(f"frames must be exactly {syms}, got {tuple(frames)}")
        fr = {s: frames[s].sort_values("Time").reset_index(drop=True) for s in syms}
        times = pd.DatetimeIndex(fr[syms[0]]["Time"])
        for s in syms:
            if not times.equals(pd.DatetimeIndex(fr[s]["Time"])):
                raise ValueError(f"{s}: Time index differs from {syms[0]} (use align_frames)")
        if times.has_duplicates:
            raise ValueError("duplicate Time rows")
        px = {s: {k: fr[s][k].to_numpy(float) for k in ("Open", "High", "Low", "Close")} for s in syms}
        dl = daily if daily is not None else {s: daily_table(fr[s]) for s in syms}
        dmap = {s: {d: (r.atr_14d, r.l_10d_prev, bool(r.entry_signal), getattr(r, "er_14d", float("nan"))) for d, r in zip(dl[s].index, dl[s].itertuples())}
                for s in syms}
        hour = times.hour.to_numpy()
        month_end = ((times + pd.Timedelta(hours=1)).month != times.month) & (hour == 23)
        days = times.normalize()

        led = Ledger(cfg.capital, cfg.r_earn)
        pos = {s: Position(cfg.f_taker, self.slips[s]) for s in syms}
        queue: Dict[str, tuple] = {}
        events: List[dict] = []
        trades: List[tuple] = []
        skips: Dict[str, int] = {}
        errors: List[str] = []
        rejects: Dict[str, int] = {}
        rows = []

        def held(kind: str, i: int) -> float:
            return sum(pos[s].qty * px[s][kind][i] for s in syms if pos[s].state == LONG_TREND)

        def close(s, tr, i, kind):
            sweep = led.close_trade(s, tr, held("Open", i))
            trades.append((s, tr))
            events.append(dict(time=times[i], symbol=s, type=tr.exit_reason, price=tr.exit_price, pi_net=tr.pi_net,
                               sweep=sweep, c_op=led.c_op))

        for i in range(len(times)):
            t = times[i]
            # 1. gap exits
            for s in syms:
                if pos[s].state == LONG_TREND:
                    tr = pos[s].gap_check(t, px[s]["Open"][i])
                    if tr is not None:
                        close(s, tr, i, "Open")
            # 2. queued entries (config symbol order; with max_open_slots: ranked by (-ER_14d, symbol))
            due = []
            for s in syms:
                q = queue.get(s)
                if q is None:
                    continue
                if q[0] < t:
                    del queue[s]
                    continue
                if q[0] > t:
                    continue
                del queue[s]
                if pos[s].state == LONG_TREND:
                    continue
                due.append((s, q))
            if cfg.max_open_slots is not None:
                due.sort(key=lambda x: (-x[1][2], x[0]))
            for s, q in due:
                if cfg.max_open_slots is not None and sum(pos[x].state == LONG_TREND for x in syms) >= cfg.max_open_slots:
                    rejects["slot_full"] = rejects.get("slot_full", 0) + 1
                    events.append(dict(time=t, symbol=s, type="reject", reason="slot_full", er=q[2], c_op=led.c_op))
                    continue
                e_op = led.e_op(held("Open", i))
                sz = size_entry(e_op, led.c_op, px[s]["Open"][i], q[1], cfg.w_max_for(s), cfg.f_taker, self.slips[s],
                                self.filters[s], risk_per_trade=cfg.risk_per_trade)
                if sz.skipped:
                    skips[sz.reason] = skips.get(sz.reason, 0) + 1
                    events.append(dict(time=t, symbol=s, type="skip", reason=sz.reason, c_op=led.c_op, e_op=e_op))
                    continue
                if cfg.heat_cap_r is not None:
                    heat = sum(pos[x].open_risk() for x in syms)
                    new_risk = max(0.0, sz.qty * sz.p_entry * (1 + cfg.f_taker) - sz.qty * sz.stop_0 * (1 - self.slips[s]) * (1 - cfg.f_taker))
                    if heat + new_risk > cfg.heat_cap_r * cfg.risk_per_trade * e_op + TOL:
                        rejects["heat_full"] = rejects.get("heat_full", 0) + 1
                        events.append(dict(time=t, symbol=s, type="reject", reason="heat_full", er=q[2], heat=heat, new_risk=new_risk, e_op=e_op))
                        continue
                c_free = led.c_op
                pos[s].fill(t, sz)
                led.open_trade(s, sz.qty, pos[s].total_entry_cost)
                events.append(dict(time=t, symbol=s, type="entry", qty=sz.qty, price=sz.p_entry, c_free=c_free,
                                   e_op=e_op, c_op=led.c_op))
            # 3. intra-bar stops
            for s in syms:
                if pos[s].state == LONG_TREND:
                    tr = pos[s].intrabar_check(t, px[s]["High"][i], px[s]["Low"][i])
                    if tr is not None:
                        close(s, tr, i, "Open")
            # 4. Earn accrual
            led.accrue_hour()
            # 5. close
            hv = held("Close", i)
            if month_end[i]:
                led.settle_month(hv)
            if hour[i] == 23:
                for s in syms:
                    row = dmap[s].get(days[i])
                    if row is None:
                        continue
                    atr, l10, sig, er = row
                    if pos[s].state == LONG_TREND:
                        pos[s].ratchet(atr, l10)
                    elif sig:
                        queue[s] = (days[i] + pd.Timedelta(days=1), atr, er)
            e_op = led.e_op(hv)
            book, coin = led.book_gap(), led.coin_gap({s: pos[s].qty for s in syms})
            if book > TOL or coin > TOL:
                errors.append(f"{t}: conservation gap book={book:.3e} coin={coin:.3e}")
            if led.c_op < -TOL:
                errors.append(f"{t}: negative C_op {led.c_op}")
            if rows and led.w_cf < rows[-1][3] - 0.0:
                errors.append(f"{t}: W_cf decreased")
            rows.append((t, led.c_op, hv, led.w_cf, led.pending, e_op, e_op / led.c0, e_op + led.w_cf,
                         sum(pos[s].state == LONG_TREND for s in syms), book, coin, led.earn_accrued, led.earn_swept,
                         led.bonus_swept))
        cols = ["time", "c_op", "held_value", "w_cf", "pending", "e_op", "i_op", "e_total", "n_long", "book_gap",
                "coin_gap", "earn_accrued_cum", "earn_swept_cum", "bonus_swept_cum"]
        tel = pd.DataFrame(rows, columns=cols)
        return RunResult(cfg.hash(), syms, cfg.capital, cfg.cost_mult, cfg.r_earn, tel, trades, events, skips, errors,
                         led, rejects)
