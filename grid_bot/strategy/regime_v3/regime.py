"""Regime v3.0 R1 – daily indicators, Kaufman ER and the 23:00 UTC MacroRegimeController (manual §2, decisions D4, D8).

Input: 1h frame with columns Time (bar open, naive UTC), Open, High, Low, Close, Volume, QuoteVolume.

Daily rule (R1 design): a UTC day counts only if all 24 hourly bars exist (Pyramid `resample_ohlcv`). Incomplete days are
absent from the daily frame: no indicator row, no regime evaluation; state and bear counter carry over. Every daily window
(SMA120d, ER14d, ATR_1d, Donchian 20d) runs over complete days. The weekly bar is the UTC week Monday 00:00 → Sunday 23:00
(Binance 1w alignment); it counts only with 7 complete days and becomes visible at its Sunday 23:00 close.

All values of day d are known at the close of its 23:00 bar. Decisions taken then execute at the 00:00 open of day d+1.
"""
from dataclasses import dataclass, field
from typing import List, Mapping, Optional

import numpy as np
import pandas as pd

from grid_bot.strategy.harvester.indicators21 import vwap_typ_quote
from grid_bot.strategy.pyramid.indicators import atr_series, resample_ohlcv

from . import config as C

REQUIRED = ("Time", "Open", "High", "Low", "Close", "Volume", "QuoteVolume")

# states and actions
WAIT = "WAIT"
HARVEST = "SIDEWAYS_HARVEST"
FREEZE = "DEFENSIVE_FREEZE"
BEAR = "BEAR_CASH_OUT"
STATES = (WAIT, HARVEST, FREEZE, BEAR)
ACTIVE = (HARVEST, FREEZE)
START_CYCLE = "START_CYCLE"
CANCEL_BUYS = "CANCEL_BUYS"
REARM_BUYS = "REARM_BUYS"
LIQUIDATE = "LIQUIDATE"


# ---- indicators ------------------------------------------------------------------------------------------------
def kaufman_er(close, n: int = C.ER_DAYS) -> np.ndarray:
    """ER_d = |C_d - C_{d-n}| / sum_{j=0..n-1} |C_{d-j} - C_{d-j-1}|, in [0, 1]; 0 when the denominator is 0; NaN for d < n."""
    c = np.asarray(close, dtype=float)
    out = np.full(len(c), np.nan)
    if len(c) <= n:
        return out
    step = np.abs(np.diff(c))                                   # step[k] = |c[k+1] - c[k]|
    den = pd.Series(step).rolling(n, min_periods=n).sum().to_numpy()   # den[k] = sum step[k-n+1..k]
    for d in range(n, len(c)):
        s = den[d - 1]
        out[d] = 0.0 if s == 0 else min(1.0, abs(c[d] - c[d - n]) / s)
    return out


def weekly_bars(d1: pd.DataFrame) -> pd.DataFrame:
    """Monday-aligned UTC weeks from complete daily bars; weeks with fewer than 7 complete days are dropped."""
    wk = d1.index - pd.to_timedelta(d1.index.day_of_week, unit="D")
    g = d1.groupby(wk)
    out = g.agg(Open=("Open", "first"), High=("High", "max"), Low=("Low", "min"), Close=("Close", "last"))
    out = out[g.size() == 7]
    out.index.name = "Time"
    return out


def _check(df: pd.DataFrame) -> pd.DataFrame:
    miss = [c for c in REQUIRED if c not in df.columns]
    if miss:
        raise ValueError(f"missing columns: {miss}")
    return df.sort_values("Time").reset_index(drop=True)


def daily_frame(df_1h: pd.DataFrame) -> pd.DataFrame:
    """One row per complete UTC day (index = day 00:00), every value known at the close of that day's 23:00 bar.

    Columns: open, high, low, close, vwap_7d, vwap_28d, atr_1d, atr_1w, d_atr_1d, d_atr_1w, sma_120d, mayer_mu, er_14d,
    donchian_h20, donchian_l20 (days d-20 .. d-1), ready, eval_time (d 23:00), exec_time (d+1 00:00).
    """
    h = _check(df_1h)
    d1 = resample_ohlcv(h, "1d")
    out = pd.DataFrame(index=d1.index)
    out["open"], out["high"], out["low"], out["close"] = d1["Open"], d1["High"], d1["Low"], d1["Close"]

    eval_time = d1.index + pd.Timedelta(hours=C.EVAL_HOUR_UTC)
    t = pd.DatetimeIndex(h["Time"])
    for col, w in (("vwap_7d", C.VWAP_7D_HOURS), ("vwap_28d", C.VWAP_28D_HOURS)):
        out[col] = pd.Series(vwap_typ_quote(h, w).to_numpy(), index=t).reindex(eval_time).to_numpy()

    out["atr_1d"] = atr_series(d1, C.ATR_N)
    wk = weekly_bars(d1)
    a1w = pd.Series(atr_series(wk, C.ATR_N), index=wk.index + pd.Timedelta(days=6))   # visible from the week's Sunday
    out["atr_1w"] = a1w.reindex(a1w.index.union(out.index)).ffill().reindex(out.index).to_numpy()

    out["d_atr_1d"] = (out["close"] - out["vwap_7d"]) / out["atr_1d"]
    out["d_atr_1w"] = (out["close"] - out["vwap_28d"]) / out["atr_1w"]
    out["sma_120d"] = out["close"].rolling(C.SMA_DAYS, min_periods=C.SMA_DAYS).mean()
    out["mayer_mu"] = np.where(out["sma_120d"].isna(), np.nan,
                               np.where(out["close"] > C.MAYER_TRIGGER * out["sma_120d"], C.MAYER_MU_HIGH, 1.0))
    out["er_14d"] = kaufman_er(out["close"].to_numpy(), C.ER_DAYS)
    out["donchian_h20"] = out["high"].shift(1).rolling(C.DONCHIAN_DAYS, min_periods=C.DONCHIAN_DAYS).max()
    out["donchian_l20"] = out["low"].shift(1).rolling(C.DONCHIAN_DAYS, min_periods=C.DONCHIAN_DAYS).min()
    out["ready"] = out[["sma_120d", "er_14d", "d_atr_1d", "d_atr_1w"]].notna().all(axis=1)
    out["eval_time"] = eval_time
    out["exec_time"] = d1.index + pd.Timedelta(days=1)
    out.index.name = "day"
    return out


# ---- regime machine --------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Decision:
    day: Optional[pd.Timestamp]
    prev: str
    state: str
    actions: tuple
    bear_count: int
    exec_time: Optional[pd.Timestamp] = None
    reason: str = ""


def bear_condition(row: Mapping) -> bool:
    return bool(row["close"] < C.BEAR_SMA_RATIO * row["sma_120d"] and row["d_atr_1w"] < C.BEAR_D_ATR_1W)


def entry_condition(row: Mapping) -> bool:
    trend_ok = row["close"] >= row["sma_120d"] or row["d_atr_1w"] >= C.ENTRY_D_ATR_1W
    return bool(trend_ok and row["er_14d"] <= C.ENTRY_ER_MAX and C.ENTRY_D_ATR_1D_MIN <= row["d_atr_1d"] <= C.ENTRY_D_ATR_1D_MAX)


def freeze_condition(row: Mapping) -> bool:
    return bool(row["er_14d"] > C.FREEZE_ER or row["d_atr_1d"] < C.FREEZE_D_ATR_1D)


def unfreeze_condition(row: Mapping) -> bool:
    return bool(row["er_14d"] <= C.UNFREEZE_ER and row["d_atr_1d"] >= C.UNFREEZE_D_ATR_1D)


@dataclass
class MacroRegimeController:
    """3-state regime machine plus WAIT (manual §2.2). Priority BEAR_CASH_OUT > DEFENSIVE_FREEZE > SIDEWAYS_HARVEST.

    `step(row)` is the pure daily evaluation. `on_bar_close(bar_time, row)` calls it only for the 23:00 UTC bar and queues
    the actions for the next open; `due(open_time)` pops the queued decisions whose exec_time <= open_time.
    The session calls `cycle_closed()` when every held lot has sold organically (also while frozen) before the evaluation.
    """
    state: str = WAIT
    bear_count: int = 0
    pending: List[Decision] = field(default_factory=list)

    def step(self, row: Mapping, day: Optional[pd.Timestamp] = None) -> Decision:
        prev = self.state
        exec_time = row.get("exec_time") if hasattr(row, "get") else None
        if not bool(row["ready"]):
            return Decision(day, prev, prev, (), self.bear_count, exec_time, "warmup")
        bear_now = bear_condition(row)
        self.bear_count = self.bear_count + 1 if bear_now else 0
        actions, reason = (), "hold"
        if self.bear_count >= C.BEAR_CONFIRM_DAYS and self.state != BEAR:
            actions = (LIQUIDATE,) if self.state in ACTIVE else ()
            self.state, reason = BEAR, "bear confirmed"
        elif self.state == BEAR and bear_now:
            reason = "bear holds"
        else:
            if self.state == BEAR:
                self.state, reason = WAIT, "bear ended"
            if self.state == WAIT:
                if entry_condition(row):
                    self.state, actions, reason = HARVEST, (START_CYCLE,), "entry"
            elif self.state == HARVEST:
                if freeze_condition(row):
                    self.state, actions, reason = FREEZE, (CANCEL_BUYS,), "freeze"
            elif self.state == FREEZE:
                if unfreeze_condition(row):
                    self.state, actions, reason = HARVEST, (REARM_BUYS,), "unfreeze"
        return Decision(day, prev, self.state, actions, self.bear_count, exec_time, reason)

    def on_bar_close(self, bar_time: pd.Timestamp, row: Optional[Mapping]) -> Optional[Decision]:
        """Evaluate only at the close of the 23:00 UTC bar of a complete day (row given); other hours change nothing."""
        if bar_time.hour != C.EVAL_HOUR_UTC or row is None:
            return None
        day = bar_time.normalize()
        dec = self.step(row, day)
        if dec.exec_time is None:
            dec = Decision(dec.day, dec.prev, dec.state, dec.actions, dec.bear_count, day + pd.Timedelta(days=1), dec.reason)
        if dec.actions:
            self.pending.append(dec)
        return dec

    def due(self, open_time: pd.Timestamp) -> List[Decision]:
        """Queued decisions to execute at this bar open (first open at or after their exec_time)."""
        ready = [d for d in self.pending if d.exec_time <= open_time]
        self.pending = [d for d in self.pending if d.exec_time > open_time]
        return ready

    def cycle_closed(self) -> None:
        """Organic sell-out of every held lot: an ACTIVE cycle (HARVEST or FREEZE) returns to WAIT."""
        if self.state in ACTIVE:
            self.state = WAIT


def run_regime(daily: pd.DataFrame, controller: Optional[MacroRegimeController] = None) -> pd.DataFrame:
    """Regime-only pass over a daily frame (no session, so no organic sell-outs). One row per day."""
    ctl = controller or MacroRegimeController()
    rows = []
    for day, r in daily.iterrows():
        d = ctl.step(r, day)
        rows.append({"day": day, "prev": d.prev, "state": d.state, "actions": d.actions, "bear_count": d.bear_count,
                     "exec_time": d.exec_time, "reason": d.reason})
    return pd.DataFrame(rows).set_index("day")


def hourly_state(times, decisions: pd.DataFrame, initial: str = WAIT) -> pd.Series:
    """Effective state per hourly bar open: the state of the last decision with exec_time <= bar time."""
    idx = pd.DatetimeIndex(times)
    s = pd.Series(decisions["state"].to_numpy(), index=pd.DatetimeIndex(decisions["exec_time"]))
    s = s[~s.index.duplicated(keep="last")]
    return s.reindex(s.index.union(idx)).ffill().reindex(idx).fillna(initial)
