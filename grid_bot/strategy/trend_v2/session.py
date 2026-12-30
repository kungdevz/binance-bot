"""Trend v2 M2 - multi-coin hourly session on the union of UTC timestamps (spec sections 4-6).
Per bar t, strictly in this order: (1) gap stops at Open, (2) queued sells FULL_EXIT / TRIM at Open, (3) queued buys TOP_UP then ENTER at
Open, (4) intra-bar stops at Low and peak update at High, (5) Close: mark to market, 23:00 UTC stop ratchet, Sunday 23:00 evaluation that
replaces every pending order, telemetry and conservation. Marks in phases 1-4 use Open_t (last Close for a coin whose bar is missing).
A coin without a bar at t has no stop check and no order execution at t; its pending order waits for its next present bar.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Optional
import numpy as np
import pandas as pd
from . import allocator as A
from . import config as C
from .indicators import REQUIRED, daily_momentum_table
from .ledger import Ledger
from .position import ClosedCycle, Position
@dataclass
class SessionResult:
    telemetry: pd.DataFrame                 # index = bar ts; c_op, w_cf, e_op, e_total, book_gap, coin_gap, n_pos
    cycles: List[ClosedCycle]
    trades: List[dict]
    skipped: List[dict]                     # orders refused by filters or cash
    errors: List[str]
    config_hash: str
    tables: Dict[str, pd.DataFrame] = field(default_factory=dict)
def _prep(frames: Mapping[str, pd.DataFrame], symbols) -> Dict[str, pd.DataFrame]:
    out = {}
    for s in symbols:
        if s not in frames:
            raise ValueError(f"no frame for {s}")
        df = frames[s]
        miss = [c for c in REQUIRED if c not in df.columns]
        if miss:
            raise ValueError(f"{s}: missing columns {miss}")
        df = df.sort_values("Time").reset_index(drop=True)
        if df["Time"].duplicated().any():
            raise ValueError(f"{s}: duplicate timestamps")
        out[s] = df
    return out
def run_session(frames: Mapping[str, pd.DataFrame], cfg: C.TrendV2Config,
                tables: Optional[Mapping[str, pd.DataFrame]] = None, trade_from: Optional[pd.Timestamp] = None) -> SessionResult:
    """`trade_from`: no order fills before it; the book stays 100% USDT until then. A Sunday 23:00 evaluation before `trade_from` queues
    orders only if the very next union bar is at or after `trade_from` (the signal of the Sunday just before a Monday `trade_from` fills
    at that open; an older signal never fills late). None = no restriction.
    """
    syms = cfg.symbols
    trade_from = None if trade_from is None else pd.Timestamp(trade_from)
    fr = _prep(frames, syms)
    tabs = {s: (tables[s] if tables is not None and s in tables else daily_momentum_table(fr[s])) for s in syms}
    U = pd.DatetimeIndex(sorted(set().union(*[set(fr[s]["Time"]) for s in syms])))
    arr = {s: fr[s].set_index("Time")[["Open", "High", "Low", "Close"]].reindex(U).to_numpy(float) for s in syms}
    flt = {s: C.exchange_filters(s, cfg.period) for s in syms}
    f, sl = cfg.f_taker, cfg.slippage
    pos = {s: Position(s, f, sl) for s in syms}
    led = Ledger(cfg.capital, C.SWEEP_SHARE)
    last_close = {s: float("nan") for s in syms}
    bought = {s: 0.0 for s in syms}
    sold = {s: 0.0 for s in syms}
    pending: Dict[str, dict] = {}
    cycles: List[ClosedCycle] = []
    trades: List[dict] = []
    skipped: List[dict] = []
    errors: List[str] = []
    atr_map = {s: tabs[s]["atr_14d"].to_dict() for s in syms}
    rows = []
    def e_op(mk) -> float:
        return led.c_op + sum(pos[s].qty * mk[s] for s in syms if pos[s].holding)
    def close_pos(ts, s, raw, reason, mk):
        q = pos[s].qty
        net, cyc = pos[s].close(ts, raw, reason)
        led.sell(net)
        sold[s] += q
        cycles.append(cyc)
        sw = led.sweep(cyc.pi_cycle, e_op(mk))
        trades.append(dict(ts=ts, symbol=s, side="SELL", kind=reason.upper(), qty=q, raw_price=raw, cash=net, sweep=sw))
    for i, ts in enumerate(U):
        present = {s: not np.isnan(arr[s][i, 0]) for s in syms}
        mk = {s: (arr[s][i, 0] if present[s] else last_close[s]) for s in syms}
        # phase 1: gap stops
        for s in syms:
            if present[s] and pos[s].holding:
                pos[s].bars_held += 1
                if pos[s].gap_hit(arr[s][i, 0]):
                    close_pos(ts, s, arr[s][i, 0], "gap_stop", mk)
                    pending.pop(s, None)
        # phase 2: queued sells
        for s in syms:
            o = pending.get(s)
            if o is None or not present[s] or o["kind"] not in (A.FULL_EXIT, A.TRIM):
                continue
            del pending[s]
            p, op = pos[s], arr[s][i, 0]
            if not p.holding:
                continue
            if o["kind"] == A.FULL_EXIT:
                close_pos(ts, s, op, "full_exit", mk)
                continue
            q = A.floor_step(p.qty - o["w_target"] * e_op(mk) / op, flt[s].step)
            if not (0 < q < p.qty) or q < flt[s].min_qty or q * p.sell_price(op) < flt[s].min_notional:
                skipped.append(dict(ts=ts, symbol=s, kind=A.TRIM, qty=q, reason="trim_filters"))
                continue
            net = p.trim(op, q)
            led.sell(net)
            sold[s] += q
            trades.append(dict(ts=ts, symbol=s, side="SELL", kind=A.TRIM, qty=q, raw_price=op, cash=net, sweep=0.0))
        # phase 3: queued buys, TOP_UP then ENTER
        e_open = e_op(mk)
        for kind in (A.TOP_UP, A.ENTER):
            for s in syms:
                o = pending.get(s)
                if o is None or o["kind"] != kind or not present[s]:
                    continue
                del pending[s]
                p, op = pos[s], arr[s][i, 0]
                if (kind == A.ENTER) == p.holding:
                    continue                                    # stale: ENTER while holding, TOP_UP while flat
                p_fill = p.buy_price(op)
                add = max(0.0, o["w_target"] * e_open - p.qty * op)
                outlay = min(add * (1 + f), led.c_op)
                q = A.floor_step(outlay / (p_fill * (1 + f)), flt[s].step)
                if q < flt[s].min_qty or q <= 0 or q * p_fill < flt[s].min_notional:
                    skipped.append(dict(ts=ts, symbol=s, kind=kind, qty=q, reason="buy_filters_or_cash"))
                    continue
                cost = p.enter(ts, op, q, o["atr"]) if kind == A.ENTER else p.top_up(op, q, o["atr"])
                led.buy(cost)
                bought[s] += q
                trades.append(dict(ts=ts, symbol=s, side="BUY", kind=kind, qty=q, raw_price=op, cash=cost, sweep=0.0))
        # phase 4: intra-bar stops, peak
        for s in syms:
            if present[s] and pos[s].holding:
                if pos[s].intrabar_hit(arr[s][i, 2]):
                    close_pos(ts, s, pos[s].p_stop, "intrabar_stop", mk)
                    pending.pop(s, None)
                else:
                    pos[s].update_peak(arr[s][i, 1])
        # phase 5: close
        for s in syms:
            if present[s]:
                last_close[s] = arr[s][i, 3]
        eo = e_op(last_close)
        day = ts.normalize()
        if ts.hour == C.EVAL_HOUR_UTC:
            for s in syms:
                if pos[s].holding and day in atr_map[s]:
                    pos[s].ratchet(atr_map[s][day])
            if ts.weekday() == C.REBALANCE_WEEKDAY:
                pending.clear()
                signals = {}
                for s in syms:
                    if day in tabs[s].index:
                        signals[s] = tabs[s].loc[day].to_dict()
                    elif pos[s].holding:
                        signals[s] = {"close": last_close[s], "warm_ready": False}
                late_ok = trade_from is None or ts >= trade_from or (i + 1 < len(U) and U[i + 1] >= trade_from)
                if eo > 0 and np.isfinite(eo) and late_ok:
                    res = A.compute_rebalance_targets(ts, signals, {s: pos[s].qty for s in syms if pos[s].holding}, eo, flt, syms)
                    for a in res.actions:
                        if a.kind != A.HOLD and a.executable:
                            pending[a.symbol] = dict(kind=a.kind, w_target=a.w_target, atr=signals.get(a.symbol, {}).get("atr_14d", float("nan")))
        et = eo + led.w_cf
        cg = max([abs(pos[s].qty - (bought[s] - sold[s])) for s in syms])
        bg = led.book_gap()
        if not (np.isfinite(et) and np.isfinite(bg)):
            errors.append(f"{ts}: non-finite equity")
        rows.append((ts, led.c_op, led.w_cf, eo, et, bg, cg, sum(1 for s in syms if pos[s].holding)))
    if trade_from is not None:
        errors.extend(f"{t['ts']}: fill before trade_from" for t in trades if t["ts"] < trade_from)
    tel = pd.DataFrame(rows, columns=["ts", "c_op", "w_cf", "e_op", "e_total", "book_gap", "coin_gap", "n_pos"]).set_index("ts")
    return SessionResult(tel, cycles, trades, skipped, errors, cfg.hash(), dict(tabs))
