"""Trend v1 T1 – causal daily indicator table (spec section 2).

Input: 1h frame with columns Time (bar open, naive UTC), Open, High, Low, Close, Volume.
A UTC day counts only if all 24 hourly bars exist; incomplete days have no row, no signal and no error. Every value of day d
is known at the close of its 23:00 UTC bar; a signal executes at the 00:00 UTC open of day d+1. Windows run over the complete
days that exist (gaps are bridged).
"""
import numpy as np
import pandas as pd

from grid_bot.strategy.pyramid.indicators import atr_series, resample_ohlcv

from . import config as C

REQUIRED = ("Time", "Open", "High", "Low", "Close", "Volume")


def kaufman_er(close, n: int = C.ER_DAYS) -> np.ndarray:
    """ER_d = |C_d - C_{d-n}| / sum_{j=0..n-1} |C_{d-j} - C_{d-j-1}| in [0, 1]; 0 if the denominator is 0; NaN for d < n."""
    c = np.asarray(close, dtype=float)
    out = np.full(len(c), np.nan)
    if len(c) <= n:
        return out
    step = np.abs(np.diff(c))
    den = pd.Series(step).rolling(n, min_periods=n).sum().to_numpy()      # den[k] = sum step[k-n+1..k]
    num = np.abs(c[n:] - c[:-n])
    d = den[n - 1:len(c) - 1]                                               # den at index d-1 for d = n .. len-1
    with np.errstate(invalid="ignore", divide="ignore"):
        out[n:] = np.where(d == 0, 0.0, np.minimum(1.0, num / d))
    return out


def daily_table(df_1h: pd.DataFrame) -> pd.DataFrame:
    """One row per complete UTC day (index = day 00:00).

    Columns: open, high, low, close, h_20d_prev (days d-20..d-1), l_10d_prev (days d-10..d-1), sma_120d, er_14d, atr_14d,
    entry_signal, eval_time (d 23:00), exec_time (d+1 00:00).
    """
    miss = [c for c in REQUIRED if c not in df_1h.columns]
    if miss:
        raise ValueError(f"missing columns: {miss}")
    h = df_1h.sort_values("Time").reset_index(drop=True)
    d1 = resample_ohlcv(h, "1d")
    out = pd.DataFrame(index=d1.index)
    out["open"], out["high"], out["low"], out["close"] = d1["Open"], d1["High"], d1["Low"], d1["Close"]
    out["h_20d_prev"] = out["high"].shift(1).rolling(C.DONCHIAN_ENTRY_DAYS, min_periods=C.DONCHIAN_ENTRY_DAYS).max()
    out["l_10d_prev"] = out["low"].shift(1).rolling(C.DONCHIAN_EXIT_DAYS, min_periods=C.DONCHIAN_EXIT_DAYS).min()
    out["sma_120d"] = out["close"].rolling(C.SMA_DAYS, min_periods=C.SMA_DAYS).mean()
    out["er_14d"] = kaufman_er(out["close"].to_numpy(), C.ER_DAYS)
    out["atr_14d"] = atr_series(d1, C.ATR_DAYS)
    out["entry_signal"] = ((out["close"] > out["h_20d_prev"]) & (out["close"] > out["sma_120d"])
                           & (out["er_14d"] > C.ER_MIN)).astype(bool)      # NaN comparisons are False
    out["eval_time"] = out.index + pd.Timedelta(hours=C.EVAL_HOUR_UTC)
    out["exec_time"] = out.index + pd.Timedelta(days=1)
    out.index.name = "day"
    return out
