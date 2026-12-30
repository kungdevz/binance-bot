"""channel_v1 R3 - causal hourly session of the channel sleeve (spec 4-5, D13, D20-D22).
Per 1h bar t, in order:
  1. held positions: count the bar, gap stop; then forced exit at the open (preempt handoff > macro breakdown > time stop);
  2. signals whose exec time is t: symbol mutex, cap, ranking by discount, sizing on E_op marked at Open_t and remaining C_op;
  3. intrabar: stop first, then TP1/TP2, then ratchet (every long position, new ones included);
  4. at Close_t: telemetry; 23:00 bar of a complete day -> macro breakdown / time stop queue for the next open.
`blocks` = {symbol: [(entry_time, exit_time)]} of the trend sleeve (inclusive); `trade_from` drops earlier signals.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from . import config as C
from .indicators import daily_table, signal_table
from .ledger import SleeveLedger
from .position import MACRO, PREEMPT, TIME_STOP, ChannelPosition
from .sizing import size_entry

TOL = 1e-9
BLOCKED = "BLOCKED_BY_TREND_MUTEX"


@dataclass
class RunResult:
    config_hash: str
    symbols: tuple
    capital: float
    cost_mult: float
    r_earn: float
    tel: pd.DataFrame
    trades: List[Tuple[str, object]]
    events: List[dict]
    skips: Dict[str, int]
    errors: List[str]
    ledger: SleeveLedger = field(repr=False, default=None)


class ChannelV1Session:
    def __init__(self, cfg: C.ChannelV1Config, filters: Optional[dict] = None):
        self.cfg = cfg
        self.filters = filters or {s: C.exchange_filters(s, cfg.period) for s in cfg.symbols}

    def run(self, frames: Dict[str, pd.DataFrame], daily: Optional[Dict[str, pd.DataFrame]] = None,
            signals: Optional[Dict[str, pd.DataFrame]] = None, blocks: Optional[Dict[str, list]] = None,
            trade_from=None) -> RunResult:
        cfg, syms = self.cfg, self.cfg.symbols
        if set(frames) != set(syms):
            raise ValueError(f"frames must be exactly {syms}, got {tuple(frames)}")
        fr = {s: frames[s].sort_values("Time").reset_index(drop=True) for s in syms}
        times = pd.DatetimeIndex(fr[syms[0]]["Time"])
        for s in syms:
            if not times.equals(pd.DatetimeIndex(fr[s]["Time"])):
                raise ValueError(f"{s}: Time index differs from {syms[0]}")
        if times.has_duplicates:
            raise ValueError("duplicate Time rows")
        px = {s: {k: fr[s][k].to_numpy(float) for k in ("Open", "High", "Low", "Close")} for s in syms}
        dl = daily if daily is not None else {s: daily_table(fr[s], cfg) for s in syms}
        sg = signals if signals is not None else {s: signal_table(fr[s], cfg, dl[s]) for s in syms}
        tf = pd.Timestamp(trade_from) if trade_from is not None else times[0]
        sigmap = {s: {t: r for t, r in zip(sg[s].index, sg[s].to_dict("records")) if t >= tf} for s in syms}
        macro = {s: {d: bool(c < C.MACRO_EXIT_MULT * m) for d, c, m in zip(dl[s].index, dl[s]["close"], dl[s]["sma_120d"])
                     if m == m} for s in syms}
        bl = {s: [(pd.Timestamp(a), pd.Timestamp(b)) for a, b in (blocks or {}).get(s, [])] for s in syms}
        trend_hold = {s: np.zeros(len(times), bool) for s in syms}      # trend long at the bar close (entry <= t < exit)
        blocked_at = {s: np.zeros(len(times), bool) for s in syms}      # mutex window, inclusive
        preempt_at = {s: set() for s in syms}
        for s in syms:
            for a, b in bl[s]:
                blocked_at[s] |= (times >= a) & (times <= b)
                trend_hold[s] |= (times >= a) & (times < b)
                preempt_at[s].add(a)
        hour, days = times.hour.to_numpy(), times.normalize()
        led = SleeveLedger(cfg.capital)
        pos = {s: ChannelPosition(cfg.f_taker, cfg.slippage, self.filters[s], cfg) for s in syms}
        dust = {s: 0.0 for s in syms}
        queued_exit: Dict[str, str] = {}
        events, trades, skips, errors, rows = [], [], {}, [], []

        def n_open():
            return sum(pos[s].open for s in syms)

        def held(kind: str, i: int) -> float:
            return sum(pos[s].qty * px[s][kind][i] for s in syms if pos[s].open)

        def credit(s, p, n_before, tr, i):
            """Credit legs added since n_before; on a closed trade also dust, ledger close and event."""
            for leg in p.legs[n_before:]:
                led.credit_leg(s, leg)
            if tr is not None:
                dust[s] = tr.dust_out
                sweep = led.close_trade(tr, held("Open", i))
                trades.append((s, tr))
                events.append(dict(time=times[i], symbol=s, type=tr.exit_reason, pi_net=tr.pi_net, sweep=sweep, c_op=led.c_op))

        def skip(reason, s, t):
            skips[reason] = skips.get(reason, 0) + 1
            events.append(dict(time=t, symbol=s, type="skip", reason=reason))

        for i in range(len(times)):
            t = times[i]
            # 1. held positions: gap stop, then forced exit at the open
            for s in syms:
                p = pos[s]
                if not p.open:
                    continue
                n0 = len(p.legs)
                tr = p.gap_check(t, px[s]["Open"][i], dust[s])
                if tr is None:
                    reason = PREEMPT if t in preempt_at[s] else queued_exit.get(s)
                    if reason:
                        tr = p.forced_exit(t, px[s]["Open"][i], reason, dust[s])
                credit(s, p, n0, tr, i)
                if tr is not None:
                    queued_exit.pop(s, None)
            # 2. entries
            cands = []
            for s in syms:
                r = sigmap[s].get(t)
                if r is None or pos[s].open:
                    continue
                if blocked_at[s][i]:
                    skip(BLOCKED, s, t)
                    continue
                cands.append((-r["discount"], syms.index(s), s, r))
            cands.sort(key=lambda x: (x[0], x[1]))
            for _, _, s, r in cands:
                if n_open() >= cfg.max_open_positions:
                    skip("max_open_positions", s, t)
                    continue
                e_op = led.e_op(held("Open", i))
                sz = size_entry(e_op, led.c_op, px[s]["Open"][i], r, cfg, self.filters[s])
                if sz.skipped:
                    skip(sz.reason, s, t)
                    continue
                pos[s].fill(t, sz)
                led.open_trade(s, sz.q_gross, sz.q_net, pos[s].total_entry_cost)
                events.append(dict(time=t, symbol=s, type="entry", qty=sz.q_gross, price=sz.p_entry, c_op=led.c_op, e_op=e_op))
            # 3. intrabar
            for s in syms:
                p = pos[s]
                if p.open:
                    n0 = len(p.legs)
                    res = p.intrabar(t, px[s]["Open"][i], px[s]["High"][i], px[s]["Low"][i], dust[s])
                    credit(s, p, n0, res[0] if res else None, i)
                    if res:
                        queued_exit.pop(s, None)
            # 4. close
            hv = held("Close", i)
            if hour[i] == 23:
                for s in syms:
                    if pos[s].open and macro[s].get(days[i], False):
                        queued_exit[s] = MACRO
            for s in syms:
                if pos[s].open and s not in queued_exit and pos[s].bars_held >= cfg.max_hold_hours:
                    queued_exit[s] = TIME_STOP
            e_op = led.e_op(hv)
            book = led.book_gap()
            coin = led.coin_gap({s: pos[s].qty for s in syms if pos[s].open}, dust)
            if book > TOL or coin > TOL:
                errors.append(f"{t}: conservation gap book={book:.3e} coin={coin:.3e}")
            if led.c_op < -TOL:
                errors.append(f"{t}: negative C_op {led.c_op}")
            if n_open() > cfg.max_open_positions:
                errors.append(f"{t}: more than {cfg.max_open_positions} open positions")
            row = [t, led.c_op, hv, led.w_cf, 0.0, e_op, e_op / led.c0, e_op + led.w_cf, n_open(), book, coin, 0.0, 0.0,
                   led.bonus_swept]
            row += [bool(pos[s].open) for s in syms] + [bool(trend_hold[s][i]) for s in syms]
            rows.append(row)
        cols = ["time", "c_op", "held_value", "w_cf", "pending", "e_op", "i_op", "e_total", "n_long", "book_gap", "coin_gap",
                "earn_accrued_cum", "earn_swept_cum", "bonus_swept_cum"] + [f"ch_{s}" for s in syms] + [f"tr_{s}" for s in syms]
        tel = pd.DataFrame(rows, columns=cols)
        return RunResult(cfg.hash(), syms, cfg.capital, cfg.cost_mult, C.R_EARN, tel, trades, events, skips, errors, led)
