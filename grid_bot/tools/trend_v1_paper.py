"""trend_v1 paper / shadow runner on Binance TH public market data (spec `.kiro/specs/trend-v1-paper/`).

Read-only: public GET endpoints of https://api.binance.th only (time, exchangeInfo, klines). No API key, no order, no account call.
All state lives in the SQLite store `grid_bot/db/trend_store.py` with `mode = 'PAPER'`; two profiles share one file:

  r10  trend_v1_r10  risk_per_trade 0.01, w_max 0.25  (reference control; same config hash as the studied 4-coin portfolio)
  r20  trend_v1_r20  risk_per_trade 0.02, w_max 0.35  (scaled candidate, forward data only)

Usage (repo root):
  python -m grid_bot.tools.trend_v1_paper init   [--db data/trend_paper.db] [--profile r10|r20|both] [--capital 40000] [--warmup-days 130]
  python -m grid_bot.tools.trend_v1_paper step   [--db ...] [--profile ...]     # run at minute 1-5 of every UTC hour
  python -m grid_bot.tools.trend_v1_paper status [--db ...] [--profile ...]     # offline, reads the database only
  python -m grid_bot.tools.trend_v1_paper report [--db ...] --html report.html --subject-file subject.txt [--run-url URL] [--since ISO] [--last-ts-file F]

Each processed hour follows the `TrendV1Session` phase order and is one SQLite transaction (crash = that hour rolls back).
Binance TH takes the 0.10% buy fee in the base coin: a position holds net_qty = gross_qty x (1 - 0.0010); an exit sells the
net quantity (plus dust) floored to stepSize and receives qty x price x (1 - 0.0010) USDT.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import os
import sys
from dataclasses import asdict
from typing import Dict, List, Optional

import pandas as pd

from grid_bot.core.binance_th_public import HOUR_MS, PublicApiError, PublicClient
from grid_bot.core.filters import Filters
from grid_bot.db.trend_store import BASE_FEE_RATE, TrendStore, net_qty_after_buy, sellable_qty, utc_iso
from grid_bot.strategy.trend_v1 import config as C
from grid_bot.strategy.trend_v1.indicators import daily_table
from grid_bot.strategy.trend_v1.ledger import Ledger
from grid_bot.strategy.trend_v1.position import FLAT_EARN, LONG_TREND, ClosedTrade, Position
from grid_bot.strategy.trend_v1.session import align_frames
from grid_bot.strategy.trend_v1.sizing import size_entry

MODE = "PAPER"
DEFAULT_DB = os.path.join("data", "trend_paper.db")
DEFAULT_CAPITAL = 40_000.0
MIN_WARMUP_DAYS = 130
DAY_MS = 24 * HOUR_MS
TOL = 1e-9
SYMBOLS = C.PORTFOLIO_SYMBOLS
PROFILES = {"r10": ("trend_v1_r10", 0.01, None), "r20": ("trend_v1_r20", 0.02, 0.35)}   # (strategy_id, risk_per_trade, w_max_override)


class PaperError(RuntimeError):
    """Refused command or a failed per-hour check (the hour is rolled back)."""


def profile_config(name: str) -> C.TrendV1Config:
    _, risk, w = PROFILES[name]
    return C.TrendV1Config(mode="portfolio", symbols=SYMBOLS, r_earn=0.0, cost_mult=1.0, risk_per_trade=risk, w_max_override=w)


def profile_names(arg: str) -> List[str]:
    if arg == "both":
        return list(PROFILES)
    if arg not in PROFILES:
        raise PaperError(f"unknown profile {arg!r}")
    return [arg]


def _ts(s: str) -> pd.Timestamp:
    return pd.Timestamp(s.replace("Z", ""))                     # naive UTC, like the backtest frames


def _iso(t) -> Optional[str]:
    return None if t is None else utc_iso(t)


def _num(x) -> Optional[float]:
    return None if x is None or not math.isfinite(float(x)) else float(x)


# ---- position with the Binance TH base-coin fee ------------------------------------------------------------------
class PaperPosition(Position):
    """`trend_v1` Position (gap test, intra-bar test, peak, ratchet unchanged) with base-coin buy fee and floored exits."""

    def __init__(self, f_taker: float, slippage: float, fee_rate: float = BASE_FEE_RATE, step: float = 1e-8):
        self.fee_rate, self.step, self.dust = float(fee_rate), float(step), 0.0
        super().__init__(f_taker, slippage)

    def _reset(self):
        super()._reset()
        self.gross_qty = self.net_qty = self.fee_coin = self.atr_entry = 0.0
        self.position_id = None

    def fill(self, time, sizing, atr: float = 0.0) -> None:
        super().fill(time, sizing)
        self.gross_qty = float(sizing.qty)
        self.fee_coin = self.gross_qty * self.fee_rate
        self.net_qty = net_qty_after_buy(self.gross_qty, self.fee_rate)
        self.qty = self.net_qty                                   # coin really held (marked to market)
        self.entry_notional = self.gross_qty * self.p_entry      # USDT paid; no USDT fee on a buy
        self.entry_fee = self.fee_coin * self.p_entry            # USDT value of the coin fee (information)
        self.total_entry_cost = self.entry_notional
        self.atr_entry = float(atr)

    def _close(self, time, exit_price: float, reason: str) -> ClosedTrade:
        held = self.net_qty + self.dust
        sold = sellable_qty(held, self.step)
        if sold <= 0:
            raise PaperError(f"nothing sellable: held {held} step {self.step}")
        gross = sold * exit_price
        fee = gross * self.fee_rate
        net = gross - fee
        pi = net - self.total_entry_cost
        t = ClosedTrade(entry_time=self.entry_time, exit_time=time, p_entry=self.p_entry, qty=sold,
                        entry_notional=self.entry_notional, entry_fee=self.entry_fee, total_entry_cost=self.total_entry_cost,
                        r_unit=self.r_unit, stop_0=self.stop_0, stop_at_exit=self.p_stop, p_peak=self.p_peak, exit_price=exit_price,
                        gross_proceeds=gross, exit_fee=fee, net_proceeds=net, pi_net=pi, r_multiple=pi / self.r_unit,
                        bars_held=self.bars_held, exit_reason=reason)
        dust = held - sold
        self.dust = 0.0 if -1e-12 < dust < 0 else dust
        self.state = FLAT_EARN
        self._reset()
        return t

    def to_state(self) -> dict:
        d = dict(vars(self))
        d["entry_time"] = _iso(self.entry_time)
        return d

    @classmethod
    def from_state(cls, d: dict) -> "PaperPosition":
        p = cls(d["f_taker"], d["slippage"], d["fee_rate"], d["step"])
        for k, v in d.items():
            setattr(p, k, v)
        p.entry_time = None if d["entry_time"] is None else _ts(d["entry_time"])
        return p


# ---- engine ------------------------------------------------------------------------------------------------------
class PaperEngine:
    """One profile. `process` runs one hour with the TrendV1Session phase order and writes through the store; the caller holds
    the transaction and saves `to_state()` in the same transaction."""

    def __init__(self, store: TrendStore, strategy_id: str, cfg: C.TrendV1Config, capital: float, filters: Dict[str, Filters],
                 state_json: Optional[str] = None):
        self.store, self.sid, self.cfg, self.syms, self.filters = store, strategy_id, cfg, cfg.symbols, filters
        self.led = Ledger(capital, cfg.r_earn)
        self.pos = {s: PaperPosition(cfg.f_taker, cfg.slippage, BASE_FEE_RATE, filters[s].step) for s in self.syms}
        self.queue: Dict[str, tuple] = {}                         # symbol -> (exec day 00:00, ATR of the signal day)
        self.bought = {s: 0.0 for s in self.syms}
        self.fee_coin = {s: 0.0 for s in self.syms}
        self.sold = {s: 0.0 for s in self.syms}
        if state_json:
            self._load(json.loads(state_json))

    def to_state(self) -> str:
        return json.dumps({"ledger": vars(self.led), "positions": {s: p.to_state() for s, p in self.pos.items()},
                           "queue": {s: [_iso(q[0]), q[1]] for s, q in self.queue.items()},
                           "bought": self.bought, "fee_coin": self.fee_coin, "sold": self.sold}, sort_keys=True)

    def _load(self, d: dict) -> None:
        self.led.__dict__.update(d["ledger"])
        self.pos = {s: PaperPosition.from_state(d["positions"][s]) for s in self.syms}
        self.queue = {s: (_ts(q[0]), q[1]) for s, q in d["queue"].items()}
        self.bought, self.fee_coin, self.sold = d["bought"], d["fee_coin"], d["sold"]

    def held(self, bars: Dict[str, tuple], k: int) -> float:
        return sum(p.qty * bars[s][k] for s, p in self.pos.items() if p.state == LONG_TREND)

    def _cid(self, s: str, t, side: str) -> str:
        return f"{self.sid}-{s}-{t:%Y%m%d%H}-{side}"

    def _close(self, s: str, pid: int, tr: ClosedTrade, t, bars) -> None:
        sweep = self.led.close_trade(s, tr, self.held(bars, 0))  # +3R sweep; other positions valued at Open_t (as the session)
        self.sold[s] += tr.qty
        self.store.close_position(pid, t, tr.exit_price, tr.net_proceeds, tr.pi_net, tr.r_multiple, sweep, tr.exit_reason)
        self.store.upsert_order(self._cid(s, t, "S"), t, s, "SELL", "MARKET", tr.qty, "FILLED", MODE, position_id=pid,
                                filled_qty=tr.qty, avg_price=tr.exit_price, fee_paid=tr.exit_fee, fee_asset="USDT")

    def process(self, t: pd.Timestamp, bars: Dict[str, tuple], daily: Optional[Dict[str, pd.DataFrame]] = None) -> List[dict]:
        """bars: symbol -> (Open, High, Low, Close) of hour t. daily: symbol -> daily_table (used on the 23:00 bar only)."""
        cfg, led, store, events = self.cfg, self.led, self.store, []
        w_cf_before = led.w_cf
        # 1. gap exits on positions held from earlier bars
        for s in self.syms:
            p = self.pos[s]
            if p.state == LONG_TREND:
                pid = p.position_id
                tr = p.gap_check(t, bars[s][0])
                if tr is not None:
                    self._close(s, pid, tr, t, bars)
                    events.append({"type": tr.exit_reason, "symbol": s})
        # 2. queued 00:00 entries, in symbol order
        for s in self.syms:
            q = self.queue.get(s)
            if q is None or q[0] > t:
                continue
            del self.queue[s]
            p = self.pos[s]
            if q[0] < t or p.state == LONG_TREND:
                continue
            flt = self.filters[s]
            e_op = led.e_op(self.held(bars, 0))
            sz = size_entry(e_op, led.c_op, bars[s][0], q[1], cfg.w_max, cfg.f_taker, cfg.slippage, flt,
                            risk_per_trade=cfg.risk_per_trade)
            reason = sz.reason if sz.skipped else ""
            if not reason:
                sell = sellable_qty(net_qty_after_buy(sz.qty, BASE_FEE_RATE), flt.step)
                if sell < flt.min_qty or sell * sz.p_entry < flt.min_notional:
                    reason = "unsellable_net"
            if reason:
                events.append({"type": "skip", "symbol": s, "reason": reason})
                continue
            p.fill(t, sz, atr=q[1])
            led.open_trade(s, p.gross_qty, p.total_entry_cost)
            self.bought[s] += p.gross_qty
            self.fee_coin[s] += p.fee_coin
            p.position_id = store.open_position(self.sid, s, t, p.p_entry, p.gross_qty, p.total_entry_cost, p.r_unit, p.atr_entry,
                                                p.p_stop, p.total_entry_cost / e_op, net_qty_coin=p.net_qty, peak_price=p.p_peak)
            store.upsert_order(self._cid(s, t, "B"), t, s, "BUY", "MARKET", p.gross_qty, "FILLED", MODE, position_id=p.position_id,
                               filled_qty=p.gross_qty, avg_price=p.p_entry, fee_paid=p.fee_coin, fee_asset=s[:-4])
            events.append({"type": "entry", "symbol": s})
        # 3. intra-bar stops (new positions included) and peak update
        for s in self.syms:
            p = self.pos[s]
            if p.state == LONG_TREND:
                pid = p.position_id
                tr = p.intrabar_check(t, bars[s][1], bars[s][2])
                if tr is not None:
                    self._close(s, pid, tr, t, bars)
                    events.append({"type": tr.exit_reason, "symbol": s})
        # 4. Earn accrual (zero on Binance TH, kept for the phase order)
        led.accrue_hour()
        # 5. close of the bar: month-end settlement; 23:00 ratchet and signal queue
        hv = self.held(bars, 3)
        if t.hour == 23 and (t + pd.Timedelta(hours=1)).month != t.month:
            led.settle_month(hv)
        if t.hour == C.EVAL_HOUR_UTC and daily is not None:
            day = t.normalize()
            for s in self.syms:
                dl = daily.get(s)
                if dl is None or day not in dl.index:
                    continue
                r = dl.loc[day]
                p, action = self.pos[s], None
                if p.state == LONG_TREND:
                    p.ratchet(r["atr_14d"], r["l_10d_prev"])
                    action = "HOLD"
                elif bool(r["entry_signal"]):
                    self.queue[s] = (day + pd.Timedelta(days=1), float(r["atr_14d"]))
                    action = "BUY_NEXT_00UTC"
                store.record_signal(t, self.sid, s, float(r["close"]), bool(r["entry_signal"]), sma_filter=_num(r["sma_120d"]),
                                    atr_14d=_num(r["atr_14d"]), queued_action=action, channel_high=_num(r["h_20d_prev"]),
                                    channel_low=_num(r["l_10d_prev"]), efficiency_ratio=_num(r["er_14d"]))
        for s, p in self.pos.items():
            if p.state == LONG_TREND:
                store.update_stop(p.position_id, p.p_stop, p.p_peak)
        e_op = led.e_op(hv)
        store.record_vault_snapshot(t, self.sid, led.c_op, led.w_cf, e_op, e_op + led.w_cf, e_op / led.c0)
        self.check(t, w_cf_before)
        return events

    def check(self, t, w_cf_before: float) -> None:
        led, errs = self.led, []
        if led.book_gap() > TOL:
            errs.append(f"book gap {led.book_gap():.3e}")
        for s, p in self.pos.items():
            held = p.net_qty if p.state == LONG_TREND else 0.0
            gap = abs(self.bought[s] - self.fee_coin[s] - self.sold[s] - held - p.dust)
            if gap > TOL:
                errs.append(f"{s} coin gap {gap:.3e}")
        if led.c_op < -TOL:
            errs.append(f"negative C_op {led.c_op}")
        if led.w_cf < w_cf_before:
            errs.append("W_cf decreased")
        db = {r["symbol"]: r["position_id"] for r in self.store.open_positions(self.sid)}
        mine = {s: p.position_id for s, p in self.pos.items() if p.state == LONG_TREND}
        if db != mine:
            errs.append(f"open positions differ: db {db} engine {mine}")
        if errs:
            raise PaperError(f"{self.sid} {t}: " + "; ".join(errs))


# ---- data --------------------------------------------------------------------------------------------------------
def _frames(store: TrendStore, syms) -> Dict[str, pd.DataFrame]:
    out = {}
    for s in syms:
        rows = store.klines(s)
        if not rows:
            raise PaperError(f"no stored klines for {s}; run init first")
        df = pd.DataFrame(rows, columns=["ms", "Open", "High", "Low", "Close", "Volume"])
        df.insert(0, "Time", pd.to_datetime(df.pop("ms"), unit="ms"))
        out[s] = df
    return align_frames(out)


def _fetch(store: TrendStore, client: PublicClient, syms, start_ms: Optional[int], now_ms: int) -> Dict[str, int]:
    new = {}
    for s in syms:
        last = store.last_kline_ms(s)
        if last is None and start_ms is None:
            raise PaperError(f"no stored klines for {s}; run init first")
        begin = start_ms if last is None else last + HOUR_MS
        new[s] = store.upsert_klines(s, client.closed_klines(s, begin, now_ms))
    return new


def _engine(store: TrendStore, name: str, st: dict) -> PaperEngine:
    cfg = profile_config(name)
    if cfg.hash() != st["config_hash"]:
        raise PaperError(f"{st['strategy_id']}: stored config hash differs from the code ({st['config_hash'][:12]} vs {cfg.hash()[:12]})")
    flt = {s: Filters(**f) for s, f in json.loads(st["filters_json"]).items()}
    return PaperEngine(store, st["strategy_id"], cfg, st["capital_usdt"], flt, st["state_json"])


# ---- commands ----------------------------------------------------------------------------------------------------
def cmd_init(store: TrendStore, client: PublicClient, names: List[str], capital: float = DEFAULT_CAPITAL,
             warmup_days: int = MIN_WARMUP_DAYS, now_ms: Optional[int] = None) -> Dict[str, str]:
    if warmup_days < MIN_WARMUP_DAYS:
        raise PaperError(f"warmup_days must be >= {MIN_WARMUP_DAYS}")
    if not (math.isfinite(capital) and capital > 0):
        raise PaperError("capital must be > 0")
    now = client.server_time_ms() if now_ms is None else int(now_ms)
    flt = client.filters(SYMBOLS)
    _fetch(store, client, SYMBOLS, (now // DAY_MS) * DAY_MS - warmup_days * DAY_MS, now)
    fr = _frames(store, SYMBOLS)
    for s in SYMBOLS:
        n = len(daily_table(fr[s]))
        if n < warmup_days:
            raise PaperError(f"{s}: only {n} complete UTC days in the warm-up (need {warmup_days})")
    times = pd.DatetimeIndex(fr[SYMBOLS[0]]["Time"])
    last_t = times[-1]
    out = {}
    for name in names:
        sid, cfg = PROFILES[name][0], profile_config(name)
        old = store.load_paper_state(sid)
        if old is not None:
            if old["config_hash"] != cfg.hash():
                raise PaperError(f"{sid} exists with another config hash")
            out[sid] = "exists"
            continue
        eng = PaperEngine(store, sid, cfg, capital, flt)
        with store.transaction():
            store.save_paper_state(sid, profile=name, mode=MODE, config_hash=cfg.hash(), config_json=cfg.to_json(), capital_usdt=capital,
                                   symbols_json=json.dumps(list(SYMBOLS)), filters_json=json.dumps({s: asdict(f) for s, f in flt.items()}),
                                   warmup_start_utc=times[0], start_ts_utc=last_t + pd.Timedelta(hours=1), last_ts_utc=last_t,
                                   n_bars=0, state_json=eng.to_state())
            store.record_vault_snapshot(last_t, sid, capital, 0.0, capital, capital, 1.0)
        out[sid] = "created"
    return out


def cmd_step(store: TrendStore, client: PublicClient, names: List[str], now_ms: Optional[int] = None) -> Dict[str, int]:
    """Fetch newly closed bars, then process every new aligned hour per profile. Returns hours processed per strategy_id."""
    states = {}
    for name in names:
        st = store.load_paper_state(PROFILES[name][0])
        if st is None:
            raise PaperError(f"{PROFILES[name][0]} is not initialized; run init first")
        states[name] = st
    now = client.server_time_ms() if now_ms is None else int(now_ms)
    _fetch(store, client, SYMBOLS, None, now)
    fr = _frames(store, SYMBOLS)
    times = pd.DatetimeIndex(fr[SYMBOLS[0]]["Time"])
    px = {s: fr[s][["Open", "High", "Low", "Close"]].to_numpy(float) for s in SYMBOLS}
    daily = {s: daily_table(fr[s]) for s in SYMBOLS}            # row of day d uses days <= d only
    out = {}
    for name, st in states.items():
        eng = _engine(store, name, st)
        last, n_bars, n = _ts(st["last_ts_utc"]), int(st["n_bars"]), 0
        for i in range(times.searchsorted(last, side="right"), len(times)):
            t = times[i]
            bars = {s: tuple(float(x) for x in px[s][i]) for s in SYMBOLS}
            with store.transaction():
                eng.process(t, bars, daily if t.hour == C.EVAL_HOUR_UTC else None)
                store.save_paper_state(eng.sid, last_ts_utc=t, n_bars=n_bars + n + 1, state_json=eng.to_state())
            n += 1
        out[eng.sid] = n
    return out


def _f(x, nd=2) -> str:
    return "-" if x is None else f"{x:,.{nd}f}"


def _pct(a, b) -> str:
    return "-" if a is None or b is None or b == 0 else f"{(a / b - 1) * 100:+.2f}%"


def cmd_status(store: TrendStore, names: List[str]) -> str:
    sids = [PROFILES[n][0] for n in names if store.load_paper_state(PROFILES[n][0]) is not None]
    if not sids:
        return "no paper profile initialized (run init)"
    st = {s: store.load_paper_state(s) for s in sids}
    v = {s: store.latest_vault(s) or {} for s in sids}
    rows = [("last bar (UTC)", lambda s: st[s]["last_ts_utc"]), ("hours processed", lambda s: str(st[s]["n_bars"])),
            ("capital C_0", lambda s: _f(st[s]["capital_usdt"])), ("C_op", lambda s: _f(v[s].get("c_op_usdt"))),
            ("W_cf", lambda s: _f(v[s].get("w_cf_usdt"))), ("E_op", lambda s: _f(v[s].get("e_op_usdt"))),
            ("E_total", lambda s: _f(v[s].get("e_total_usdt"))), ("I_op", lambda s: _f(v[s].get("i_op_ratio"), 4)),
            ("W_cf high-water mark", lambda s: _f(store.latest_hwm(s))),
            ("open LONG_TREND", lambda s: str(len(store.open_positions(s))))]
    w = 22
    lines = ["trend_v1 PAPER (Binance TH public data, no orders)", f"{'':<{w}}" + "".join(f"{s:>22}" for s in sids)]
    lines += [f"{label:<{w}}" + "".join(f"{fn(s):>22}" for s in sids) for label, fn in rows]
    for s in sids:
        last_ms = int(_ts(st[s]["last_ts_utc"]).value // 10**6)
        lines += ["", f"[{s}] open positions"]
        pos = store.open_positions(s)
        if pos:
            lines.append(f"  {'symbol':<9}{'net_qty_coin':>16}{'entry_price':>14}{'peak_price':>14}{'stop_price':>14}{'mark':>14}{'unreal_R':>10}")
            for p in pos:
                mark = store.last_close(p["symbol"], last_ms)
                ur = None if mark is None else (p["net_qty_coin"] * mark - p["entry_cost_usdt"]) / p["r_unit_usdt"]
                lines.append(f"  {p['symbol']:<9}{p['net_qty_coin']:>16.8f}{p['entry_price']:>14,.2f}{p['peak_price']:>14,.2f}"
                             f"{p['stop_price']:>14,.2f}{_f(mark):>14}{_f(ur):>10}")
        else:
            lines.append("  none")
        held = {p["symbol"] for p in pos}
        flat = [x for x in json.loads(st[s]["symbols_json"]) if x not in held]
        lines.append(f"[{s}] flat symbols, latest 23:00 UTC evaluation")
        lines.append(f"  {'symbol':<9}{'eval (UTC)':>22}{'close':>14}{'vs H_20d_prev':>15}{'vs SMA_120d':>13}{'ER_14d':>9}{'signal':>8}")
        for x in flat:
            sg = store.signals(s, x)
            if not sg:
                lines.append(f"  {x:<9}{'no evaluation yet':>22}")
                continue
            g = sg[-1]
            er = "-" if g["efficiency_ratio"] is None else f"{g['efficiency_ratio']:.3f}"
            lines.append(f"  {x:<9}{g['eval_ts_utc']:>22}{g['close_price']:>14,.2f}{_pct(g['close_price'], g['channel_high']):>15}"
                         f"{_pct(g['close_price'], g['sma_filter']):>13}{er:>9}{'yes' if g['eligible'] else 'no':>8}")
    lines.append(f"\nentry needs close > H_20d_prev, close > SMA_120d and ER_14d > {C.ER_MIN}")
    return "\n".join(lines)


# ---- e-mail report (spec R6) -------------------------------------------------------------------------------------
GRAD_DAYS = 90                  # graduation thresholds approved by the user 2026-12-30
GRAD_CLOSED = 8
LABEL = {"trend_v1_r10": "r10 (1% risk, w_max 0.25)", "trend_v1_r20": "r20 (2% risk, w_max 0.35)"}


def profile_summary(store: TrendStore, sid: str, since: Optional[str] = None) -> dict:
    """Numbers for the report of one profile. Reads the database only. `since` (ISO time of the previous report's last bar) replaces the
    default window of 24 hours before the last bar, so consecutive reports never skip or repeat a trade."""
    st = store.load_paper_state(sid)
    cap = float(st["capital_usdt"])
    hist = store.vault_history(sid)
    last = hist[-1]
    last_t, start_t = _ts(st["last_ts_utc"]), _ts(st["start_ts_utc"])
    day_ago = utc_iso(since) if since else utc_iso(last_t - pd.Timedelta(hours=24))
    prev = [r for r in hist if r["ts_utc"] <= day_ago]
    base24 = (prev[-1] if prev else hist[0])["e_total_usdt"]
    peak, mdd = -math.inf, 0.0
    for r in hist:
        peak = max(peak, r["e_total_usdt"])
        mdd = max(mdd, (peak - r["e_total_usdt"]) / peak if peak > 0 else 0.0)
    pos = store.positions(sid)
    closed = [p for p in pos if p["status"] == "CLOSED"]
    last_ms = int(last_t.value // 10**6)
    opened = []
    for p in pos:
        if p["status"] != "LONG_TREND":
            continue
        mark = store.last_close(p["symbol"], last_ms)
        unreal = None if mark is None else p["net_qty_coin"] * mark - p["entry_cost_usdt"]
        opened.append({**p, "mark": mark, "unreal_usdt": unreal, "unreal_r": None if unreal is None else unreal / p["r_unit_usdt"],
                       "to_stop": None if mark is None else p["stop_price"] / mark - 1.0})
    activity = []
    for p in pos:
        if p["entry_ts_utc"] > day_ago:
            activity.append((p["entry_ts_utc"], "BUY", p["symbol"], f"{p['net_qty_coin']:.8g} @ {p['entry_price']:,.2f}, stop {p['stop_price']:,.2f}"))
        if p["exit_ts_utc"] and p["exit_ts_utc"] > day_ago:
            txt = (f"{p['exit_reason']} @ {p['exit_price']:,.2f}, P&L {p['pi_net_usdt']:+,.2f} USDT ({p['r_multiple']:+.2f} R)"
                   + (f", {p['swept_w_cf_usdt']:,.2f} swept to W_cf" if p["swept_w_cf_usdt"] else ""))
            activity.append((p["exit_ts_utc"], "SELL", p["symbol"], txt))
    signals = {}
    for s in json.loads(st["symbols_json"]):
        sg = store.signals(sid, s)
        signals[s] = sg[-1] if sg else None
    wins = [p for p in closed if p["pi_net_usdt"] > 0]
    return {"sid": sid, "capital": cap, "last_ts": st["last_ts_utc"], "start_ts": st["start_ts_utc"], "n_bars": int(st["n_bars"]),
            "days": max(0.0, (last_t - start_t + pd.Timedelta(hours=1)) / pd.Timedelta(days=1)),
            "e_total": last["e_total_usdt"], "e_op": last["e_op_usdt"], "c_op": last["c_op_usdt"], "w_cf": last["w_cf_usdt"],
            "i_op": last["i_op_ratio"], "hwm": store.latest_hwm(sid), "pnl": last["e_total_usdt"] - cap,
            "pnl_pct": last["e_total_usdt"] / cap - 1.0, "pnl_24h": last["e_total_usdt"] - base24, "mdd": mdd,
            "n_closed": len(closed), "n_wins": len(wins), "realized": sum(p["pi_net_usdt"] for p in closed),
            "avg_r": sum(p["r_multiple"] for p in closed) / len(closed) if closed else None,
            "open": opened, "activity": sorted(activity), "signals": signals}


def _esc(x) -> str:
    return html.escape(str(x))


def _money(x, sign=False) -> str:
    if x is None:
        return "-"
    color = "" if not sign or abs(x) < 0.005 else ("color:#127a2f;" if x > 0 else "color:#b3261e;")
    return f'<span style="{color}">{_esc(format(x, "+,.2f" if sign else ",.2f"))}</span>'


def _pctv(x, sign=True) -> str:
    if x is None:
        return "-"
    color = "" if not sign or abs(x) < 5e-5 else ("color:#127a2f;" if x > 0 else "color:#b3261e;")
    return f'<span style="{color}">{_esc(format(x * 100, "+.2f" if sign else ".2f"))}%</span>'


TD = 'style="padding:4px 10px;border-bottom:1px solid #e0e0e0;text-align:{a};"'
TH = 'style="padding:4px 10px;border-bottom:2px solid #9e9e9e;text-align:{a};background:#f5f5f5;"'


def _table(headers, rows, first_left=True) -> str:
    a = lambda i: "left" if (i == 0 and first_left) else "right"   # noqa: E731
    h = "".join(f"<th {TH.format(a=a(i))}>{_esc(x)}</th>" for i, x in enumerate(headers))
    b = "".join("<tr>" + "".join(f"<td {TD.format(a=a(i))}>{x}</td>" for i, x in enumerate(r)) + "</tr>" for r in rows)
    return f'<table style="border-collapse:collapse;font-size:14px;margin:6px 0 14px 0;">{"<tr>" + h + "</tr>" if headers else ""}{b}</table>'


def cmd_report(store: TrendStore, names: List[str], run_url: Optional[str] = None, since: Optional[str] = None):
    """(subject, html) of the e-mail report. Reads the database only. `since`: see profile_summary."""
    sids = [PROFILES[n][0] for n in names if store.load_paper_state(PROFILES[n][0]) is not None]
    if not sids:
        return "trend_v1 paper: no profile initialized", "<p>No paper profile is initialized (run init).</p>"
    S = [profile_summary(store, s, since) for s in sids]
    win = "Since the previous report" if since else "Last 24 hours"
    win_l = "since the previous report" if since else "in the last 24 hours"
    day = S[0]["last_ts"][:10]
    subject = f"trend_v1 paper {day} | " + " | ".join(
        f"{s['sid'].split('_')[-1]} {s['e_total']:,.0f} USDT ({s['pnl_pct'] * 100:+.2f}%), {len(s['open'])} open" for s in S)
    out = ['<div style="font-family:Arial,Helvetica,sans-serif;color:#202124;max-width:900px;">',
           f'<h2 style="margin:0 0 4px 0;">trend_v1 paper report, {_esc(day)}</h2>',
           f'<p style="margin:0 0 12px 0;color:#5f6368;">Binance TH public data, simulated fills, no real orders. Last processed bar: '
           f'{_esc(S[0]["last_ts"])} (bar open time, UTC). Start capital {S[0]["capital"]:,.0f} USDT per profile.</p>']
    # summary sentences
    out.append('<h3 style="margin:10px 0 4px 0;">Summary</h3><ul style="margin:0 0 10px 18px;padding:0;">')
    for s in S:
        held = ", ".join(p["symbol"] for p in s["open"]) or "none"
        out.append(f"<li><b>{_esc(LABEL.get(s['sid'], s['sid']))}</b>: total equity {_money(s['e_total'])} USDT, "
                   f"{_money(s['pnl'], True)} USDT ({_pctv(s['pnl_pct'])}) since start, {_money(s['pnl_24h'], True)} USDT {win_l}. "
                   f"Max drawdown {_pctv(s['mdd'], False)}. Holding: {_esc(held)}. Closed trades: {s['n_closed']}"
                   + (f" ({s['n_wins']} wins, realized {_money(s['realized'], True)} USDT, average {s['avg_r']:+.2f} R)" if s["n_closed"] else "")
                   + ".</li>")
    out.append("</ul>")
    # side-by-side numbers
    rows = [("Total equity E_total (USDT)", "e_total", _money), ("Change since start (USDT)", "pnl", lambda x: _money(x, True)),
            ("Change since start (%)", "pnl_pct", _pctv), (f"Change {win_l} (USDT)", "pnl_24h", lambda x: _money(x, True)),
            ("Max drawdown of E_total", "mdd", lambda x: _pctv(x, False)), ("Cash C_op (USDT)", "c_op", _money),
            ("Operating equity E_op (USDT)", "e_op", _money), ("Cash-flow wallet W_cf (USDT)", "w_cf", _money),
            ("I_op = E_op / C_0", "i_op", lambda x: _esc(f"{x:.4f}")), ("Open positions", "open", lambda x: str(len(x))),
            ("Closed trades (wins)", "n_closed", None)]
    body = []
    for label, k, fn in rows:
        if fn is None:
            body.append([_esc(label)] + [f"{s['n_closed']} ({s['n_wins']})" for s in S])
        else:
            body.append([_esc(label)] + [fn(s[k]) for s in S])
    out.append('<h3 style="margin:10px 0 4px 0;">Accounts</h3>' + _table([""] + [LABEL.get(s["sid"], s["sid"]) for s in S], body))
    # activity
    out.append(f'<h3 style="margin:10px 0 4px 0;">{win}' + (f' ({_esc(since)} to {_esc(S[0]["last_ts"])})' if since else '') + '</h3>')
    act = [[_esc(s["sid"]), _esc(t), _esc(side), _esc(sym), _esc(txt)] for s in S for (t, side, sym, txt) in s["activity"]]
    out.append(_table(["Profile", "Time (UTC)", "Side", "Symbol", "Detail"], act) if act
               else f"<p style=\"margin:0 0 10px 0;\">No trades {win_l}.</p>")
    # open positions
    out.append('<h3 style="margin:10px 0 4px 0;">Open positions</h3>')
    op = [[_esc(s["sid"]), _esc(p["symbol"]), _esc(f"{p['net_qty_coin']:.8g}"), _money(p["entry_price"]), _money(p["mark"]),
           _money(p["stop_price"]), _pctv(p["to_stop"]), _money(p["unreal_usdt"], True),
           "-" if p["unreal_r"] is None else _esc(f"{p['unreal_r']:+.2f}")] for s in S for p in s["open"]]
    out.append(_table(["Profile", "Symbol", "Coin held", "Entry", "Mark", "Stop", "Stop vs mark", "Unrealized USDT", "Unrealized R"], op)
               if op else "<p style=\"margin:0 0 10px 0;\">No open positions.</p>")
    # signals (identical inputs for both profiles: show the first profile's evaluation)
    out.append('<h3 style="margin:10px 0 4px 0;">Entry signals (latest 23:00 UTC daily close)</h3>')
    sg = S[0]["signals"]
    if all(v is None for v in sg.values()):
        out.append("<p style=\"margin:0 0 10px 0;\">No daily evaluation yet. The first one uses the 23:00 UTC bar, which closes at "
                   "00:00 UTC; a signal buys at the next 00:00 UTC open.</p>")
    else:
        rows = []
        for sym, g in sg.items():
            if g is None:
                rows.append([_esc(sym), "-", "-", "-", "-", "-", "not evaluated", "-"])
                continue
            need = None if not g["channel_high"] else g["channel_high"] / g["close_price"] - 1.0
            rows.append([_esc(sym), _esc(g["eval_ts_utc"][:10]), _money(g["close_price"]), _pctv(None if not g["channel_high"] else g["close_price"] / g["channel_high"] - 1),
                         _pctv(None if not g["sma_filter"] else g["close_price"] / g["sma_filter"] - 1),
                         "-" if g["efficiency_ratio"] is None else _esc(f"{g['efficiency_ratio']:.2f}"),
                         _esc("yes" if g["eligible"] else ("no" + (f" (needs {need * 100:+.1f}% to break out)" if need is not None and need > 0 else ""))),
                         _esc(", ".join(x["sid"].split("_")[-1] + (" (buys at next 00:00 UTC)" if (x["signals"].get(sym) or {}).get("queued_action") == "BUY_NEXT_00UTC" else "")
                                        for x in S if any(o["symbol"] == sym for o in x["open"])
                                        or (x["signals"].get(sym) or {}).get("queued_action") == "BUY_NEXT_00UTC") or "-")])
        out.append(_table(["Symbol", "Day", "Close", "Close vs 20-day high", "Close vs SMA 120", f"ER 14 (> {C.ER_MIN})", "Entry signal",
                           "Held by"], rows))
        out.append(f'<p style="margin:0 0 10px 0;color:#5f6368;">A buy needs all three: close above the 20-day high, close above the '
                   f'120-day average, and efficiency ratio above {C.ER_MIN}.</p>')
    # health and graduation
    out.append('<h3 style="margin:10px 0 4px 0;">Run health and graduation progress</h3>')
    hl = [[_esc(s["sid"]), _esc(s["start_ts"]), str(s["n_bars"]), _esc(f"{s['days']:.1f} / {GRAD_DAYS}"),
           _esc(f"{s['n_closed']} / {GRAD_CLOSED}"), _money(s["hwm"])] for s in S]
    out.append(_table(["Profile", "Started (UTC)", "Hours processed", "Days running", "Closed positions", "W_cf high-water mark"], hl))
    if run_url:
        out.append(f'<p style="margin:0;color:#5f6368;">Run log: <a href="{_esc(run_url)}">{_esc(run_url)}</a></p>')
    out.append("</div>")
    return subject, "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="trend_v1_paper", description="trend_v1 paper runner on Binance TH public data (read-only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("init", "step", "status", "report"):
        sp = sub.add_parser(name)
        sp.add_argument("--db", default=DEFAULT_DB)
        sp.add_argument("--profile", default="both", choices=["r10", "r20", "both"])
        if name == "init":
            sp.add_argument("--capital", type=float, default=DEFAULT_CAPITAL, help="USDT per profile")
            sp.add_argument("--warmup-days", type=int, default=MIN_WARMUP_DAYS)
        if name == "report":
            sp.add_argument("--html", required=True, help="output HTML file")
            sp.add_argument("--subject-file", required=True, help="output file with the one-line subject")
            sp.add_argument("--run-url", default=None)
            sp.add_argument("--since", default=None, help="ISO time of the previous report's last bar (trade window start)")
            sp.add_argument("--last-ts-file", default=None, help="write this report's last bar time (ISO) to the file")
    a = ap.parse_args(argv)
    names = profile_names(a.profile)
    if a.cmd == "report":
        if not os.path.isfile(a.db):
            print(f"no database at {a.db} (run init)")
            return 1
        with TrendStore(a.db) as store:
            subject, html_text = cmd_report(store, names, a.run_url, a.since)
            last_ts = max(store.load_paper_state(PROFILES[n][0])["last_ts_utc"] for n in names if store.load_paper_state(PROFILES[n][0]))
        with open(a.html, "w", encoding="utf-8") as fh:
            fh.write(html_text)
        with open(a.subject_file, "w", encoding="utf-8") as fh:
            fh.write(subject + "\n")
        if a.last_ts_file:
            with open(a.last_ts_file, "w", encoding="utf-8") as fh:
                fh.write(last_ts + "\n")
        print(subject)
        return 0
    if a.cmd == "status" and not os.path.isfile(a.db):
        print(f"no database at {a.db} (run init)")
        return 1
    os.makedirs(os.path.dirname(os.path.abspath(a.db)), exist_ok=True)
    with TrendStore(a.db) as store:
        try:
            if a.cmd == "init":
                print(json.dumps(cmd_init(store, PublicClient(), names, a.capital, a.warmup_days)))
            elif a.cmd == "step":
                print(json.dumps(cmd_step(store, PublicClient(), names)))
            print(cmd_status(store, names))
        except (PaperError, PublicApiError) as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
