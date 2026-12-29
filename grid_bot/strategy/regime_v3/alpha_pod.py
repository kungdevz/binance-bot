"""Regime v3.0 R4 – house-money alpha pod: isolated USD-M perp breakout trader funded only by V_alpha (manual §5).

Signals (spot daily frame, 23:00 UTC close of day d, regime after that close's evaluation), executed at the next bar's perp open:
  LONG : ER14d > 0.45 and Close_d > H20_{d-1} and Close_d > SMA120d
  SHORT: ER14d > 0.45 and Close_d < L20_{d-1} and regime == BEAR_CASH_OUT
Entry only with no open position and V_alpha >= 100 USDT (at the decision and at the open).
Size: R_unit = 0.08 V_entry; Q = floor(min(R_unit / (2 ATR_4h), 3 V_entry / (P (1 + 3 f))) / step); skip below minQty / minNotional.
Margin M = Q P / 3 (isolated), so M + entry fee <= V_entry. Stops: initial P -/+ 2 ATR_4h_entry; at each completed 4h bar close
(03:00, 07:00, ..., 23:00 UTC bars) a monotonic Chandelier ratchet with 3 ATR_4h_t from the peak / trough since entry, effective
from the next bar. Hourly checks: at the open funding first (positions held through the timestamp; rate > 0: longs pay), then a
gap through the stop fills at Open (1 -/+ s), or a gap through the liquidation price loses M; intra-bar the nearer of stop and
liquidation price triggers first (stop fill at P_stop (1 -/+ s)). Prices are perp klines (user rule); s = Harvester 3-term taker
slippage on the previous perp bar. All PnL, fees and funding move V_alpha only, floored at 0 (isolation); a closed trade with
net profit >= 3 R_unit sweeps 50% of it to W_cf.
"""
from dataclasses import dataclass, field
from typing import List, Mapping, Optional

import numpy as np
import pandas as pd

from grid_bot.strategy.harvester.session import taker_slippage
from grid_bot.strategy.pyramid.grid_math import floor_to
from grid_bot.strategy.pyramid.indicators import atr_series, resample_ohlcv

from . import config as C
from .regime import BEAR

LONG, SHORT = 1, -1


@dataclass(frozen=True)
class PerpFilters:
    step: float
    min_qty: float
    min_notional: float


@dataclass
class Position:
    side: int
    qty: float
    entry: float
    stop: float
    liq: float
    margin: float
    r_unit: float
    v_entry: float
    atr_entry: float
    bar_in: int
    entry_fee: float
    extreme: float              # peak (long) / trough (short) since entry
    funding: float = 0.0        # net funding received (< 0: paid)


@dataclass(frozen=True)
class AlphaTrade:
    side: int
    bar_in: int
    bar_out: int
    entry: float
    exit: float
    qty: float
    r_unit: float
    gross: float
    fees: float
    funding: float
    net: float
    swept: float
    reason: str                 # "stop" | "gap_stop" | "liquidation"

    @property
    def r_multiple(self) -> float:
        return self.net / self.r_unit if self.r_unit > 0 else float("nan")


# ---- pure rules ------------------------------------------------------------------------------------------------------
def _ok(x) -> bool:
    return x is not None and x == x


def signal(row: Optional[Mapping], regime: str) -> int:
    """+1 long, -1 short, 0 none (NaN never signals)."""
    if row is None:
        return 0
    er, c, sma, h20, l20 = (row.get(k) for k in ("er_14d", "close", "sma_120d", "donchian_h20", "donchian_l20"))
    if not (_ok(er) and _ok(c) and er > C.ALPHA_ER):
        return 0
    if _ok(h20) and _ok(sma) and c > h20 and c > sma:
        return LONG
    if _ok(l20) and c < l20 and regime == BEAR:
        return SHORT
    return 0


def size(v_entry: float, p_entry: float, atr_4h: float, fee: float, flt: PerpFilters) -> float:
    """Contracts (coin) after both caps and exchange rounding; 0.0 when below minQty / minNotional or inputs invalid."""
    if not (v_entry > 0 and p_entry > 0 and _ok(atr_4h) and atr_4h > 0):
        return 0.0
    q_raw = C.ALPHA_RISK * v_entry / (C.ALPHA_STOP_ATR * atr_4h)
    q_lev = C.ALPHA_LEV_MAX * v_entry / (p_entry * (1 + fee * C.ALPHA_LEV_MAX))
    q = floor_to(float(min(q_raw, q_lev)), flt.step)
    if q < flt.min_qty or q * p_entry < flt.min_notional:
        return 0.0
    return q


def initial_stop(side: int, p_entry: float, atr_4h: float) -> float:
    return p_entry - side * C.ALPHA_STOP_ATR * atr_4h


def ratchet(side: int, stop: float, extreme: float, atr_4h: float) -> float:
    """Monotonic Chandelier: long max(stop, peak - 3 ATR), short min(stop, trough + 3 ATR)."""
    if not _ok(atr_4h):
        return stop
    cand = extreme - side * C.ALPHA_TRAIL_ATR * atr_4h
    return max(stop, cand) if side == LONG else min(stop, cand)


def liq_price(side: int, p_entry: float, qty: float, margin: float, mm: float = C.PERP_MAINT_MARGIN) -> float:
    """Price at which the loss leaves only the maintenance margin: long (P - M/Q) / (1 - mm), short (P + M/Q) / (1 + mm)."""
    return (p_entry - margin / qty) / (1 - mm) if side == LONG else (p_entry + margin / qty) / (1 + mm)


def sweep_amount(net: float, r_unit: float) -> float:
    return C.ALPHA_SWEEP_SHARE * net if net > 0 and net >= C.ALPHA_SWEEP_R * r_unit else 0.0


# ---- pod ---------------------------------------------------------------------------------------------------------------
@dataclass
class AlphaPod:
    flt: PerpFilters
    symbol: str
    cost_mult: float = 1.0
    pos: Optional[Position] = None
    pending: Optional[dict] = None
    trades: List[AlphaTrade] = field(default_factory=list)
    signals: int = 0
    blocked_low_v: int = 0
    skipped_size: int = 0
    skipped_no_bar: int = 0
    absorbed: float = 0.0       # loss beyond V_alpha eaten by isolation (never reaches the core vaults)

    @property
    def fee(self) -> float:
        return C.PERP_TAKER_FEE * self.cost_mult

    # ---- data ---------------------------------------------------------------------------------------------------------
    def prepare(self, time: pd.DatetimeIndex, perp: pd.DataFrame, funding: Optional[pd.DataFrame] = None) -> None:
        """Align perp klines (Time, Open, High, Low, Close, Volume) and funding (Time, Rate) to the session's hourly bars."""
        p = perp.sort_values("Time").drop_duplicates("Time").reset_index(drop=True)
        p["Time"] = pd.to_datetime(p["Time"])
        idx = pd.DatetimeIndex(p["Time"])
        x = p.set_index("Time").reindex(time)
        self.po, self.ph, self.pl, self.pc = (np.array(x[k], dtype=float) for k in ("Open", "High", "Low", "Close"))
        self.pv = np.array(x["Volume"], dtype=float)
        a1h = pd.Series(atr_series(p), index=idx)
        self.atr_1h = a1h.reindex(a1h.index.union(time)).ffill().reindex(time).to_numpy()
        h4 = resample_ohlcv(p, "4h")
        a4 = pd.Series(atr_series(h4), index=h4.index + pd.Timedelta(hours=3))      # visible at the 4h bar's last hourly close
        self.is_4h_close = np.asarray(time.isin(a4.index))
        self.atr_4h = a4.reindex(a4.index.union(time)).ffill().reindex(time).to_numpy()
        rate = np.zeros(len(time))
        if funding is not None and len(funding):
            f = funding.copy()
            f["Time"] = pd.to_datetime(f["Time"])
            fs = f.groupby("Time")["Rate"].sum()
            rate = fs.reindex(time).fillna(0.0).to_numpy(float)
        self.rate = rate

    def _slip(self, qty: float, i: int) -> float:
        j = i - 1 if i > 0 else i
        return taker_slippage(self.symbol, qty, self.atr_1h[j], self.pc[j], self.pv[j], self.cost_mult)

    # ---- money (V_alpha only) -----------------------------------------------------------------------------------------
    def _book(self, ledger, x: float) -> float:
        floor = -ledger.v_alpha
        if x < floor:
            self.absorbed += floor - x
            x = floor
        ledger.alpha_pnl(x)
        return x

    def unrealized(self, i: int) -> float:
        if self.pos is None or not _ok(self.pc[i]):
            return 0.0
        p = self.pos
        return max(-p.margin, p.side * p.qty * (self.pc[i] - p.entry))

    def equity(self, ledger, i: int) -> float:
        return ledger.v_alpha + self.unrealized(i)

    # ---- trade lifecycle ----------------------------------------------------------------------------------------------
    def _enter(self, sess, i: int, side: int, atr_4h: float) -> None:
        lg, o = sess.ledger, self.po[i]
        v = lg.v_alpha
        if v < C.ALPHA_MIN_V:
            self.blocked_low_v += 1
            return
        q0 = size(v, o, atr_4h, self.fee, self.flt)
        if q0 <= 0:
            self.skipped_size += 1
            return
        px = float(o * (1 + side * self._slip(q0, i)))
        q = size(v, px, atr_4h, self.fee, self.flt)
        if q <= 0:
            self.skipped_size += 1
            return
        fee = q * px * self.fee
        margin = q * px / C.ALPHA_LEV_MAX
        self._book(lg, -fee)
        self.pos = Position(side, q, px, initial_stop(side, px, atr_4h), liq_price(side, px, q, margin), margin,
                            C.ALPHA_RISK * v, v, atr_4h, i, fee, px)

    def _exit(self, sess, i: int, px: float, reason: str) -> None:
        p, lg = self.pos, sess.ledger
        if reason == "liquidation":
            gross, fee = -p.margin, 0.0
        else:
            gross, fee = p.side * p.qty * (px - p.entry), p.qty * px * self.fee
        self._book(lg, gross - fee)
        net = gross - p.entry_fee - fee + p.funding
        sw = sweep_amount(net, p.r_unit)
        if sw > 0:
            lg.sweep_alpha(min(sw, lg.v_alpha))
        self.trades.append(AlphaTrade(p.side, p.bar_in, i, p.entry, px, p.qty, p.r_unit, gross, p.entry_fee + fee, p.funding,
                                      net, sw, reason))
        self.pos = None

    # ---- session hooks ------------------------------------------------------------------------------------------------
    def on_open(self, sess, i: int) -> None:
        o = self.po[i]
        if self.pos is not None and _ok(o):
            p = self.pos
            if self.rate[i]:
                f = -p.side * self.rate[i] * p.qty * o
                p.funding += self._book(sess.ledger, f)
            if (p.side == LONG and o <= p.liq) or (p.side == SHORT and o >= p.liq):
                self._exit(sess, i, p.liq, "liquidation")
            elif (p.side == LONG and o <= p.stop) or (p.side == SHORT and o >= p.stop):
                self._exit(sess, i, float(o * (1 - p.side * self._slip(p.qty, i))), "gap_stop")
        if self.pending is not None:
            pend, self.pending = self.pending, None
            if not _ok(o):
                self.skipped_no_bar += 1
            elif self.pos is None:
                self._enter(sess, i, pend["side"], pend["atr_4h"])

    def on_intra(self, sess, i: int) -> None:
        p = self.pos
        if p is None or not (_ok(self.pl[i]) and _ok(self.ph[i])):
            return
        adverse = self.pl[i] if p.side == LONG else self.ph[i]
        hit_stop = adverse <= p.stop if p.side == LONG else adverse >= p.stop
        hit_liq = adverse <= p.liq if p.side == LONG else adverse >= p.liq
        stop_first = (p.stop >= p.liq) if p.side == LONG else (p.stop <= p.liq)
        if hit_stop and (stop_first or not hit_liq):
            self._exit(sess, i, float(p.stop * (1 - p.side * self._slip(p.qty, i))), "stop")
        elif hit_liq:
            self._exit(sess, i, p.liq, "liquidation")
        else:
            p.extreme = max(p.extreme, self.ph[i]) if p.side == LONG else min(p.extreme, self.pl[i])

    def on_close(self, sess, i: int) -> None:
        if self.pos is not None and self.is_4h_close[i]:
            self.pos.stop = ratchet(self.pos.side, self.pos.stop, self.pos.extreme, self.atr_4h[i])
        t = sess.time[i]
        if t.hour != C.EVAL_HOUR_UTC or self.pos is not None:
            return
        side = signal(sess.daily_rows.get(t.normalize()), sess.ctl.state)
        if side == 0:
            return
        self.signals += 1
        if sess.ledger.v_alpha < C.ALPHA_MIN_V:
            self.blocked_low_v += 1
            return
        self.pending = {"side": side, "atr_4h": float(self.atr_4h[i]), "bar": i}

    # ---- report ---------------------------------------------------------------------------------------------------------
    def stats(self) -> dict:
        n = len(self.trades)
        return {"alpha_trades": n, "alpha_win_rate": (sum(t.net > 0 for t in self.trades) / n) if n else float("nan"),
                "alpha_net_pnl": float(sum(t.net for t in self.trades)), "alpha_swept_to_wallet": float(sum(t.swept for t in self.trades)),
                "alpha_liquidations": sum(t.reason == "liquidation" for t in self.trades), "alpha_signals": self.signals,
                "alpha_blocked_low_v": self.blocked_low_v, "alpha_skipped_size": self.skipped_size, "alpha_absorbed": self.absorbed}
