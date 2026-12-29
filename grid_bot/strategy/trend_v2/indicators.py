"""Trend v2 M1 – causal daily momentum table (spec section 2).

Input: 1h frame with columns Time (bar open, naive UTC), Open, High, Low, Close, Volume.
A UTC day counts only if all 24 hourly bars exist; incomplete days have no row, no signal and no error. Every value of day d is
known at the close of its 23:00 UTC bar; a decision executes at the 00:00 UTC open of day d+1. Windows run over the complete days that
exist (incomplete days are bridged: "d-30" means 30 rows back, "previous day" means the previous row).
"""
import numpy as np
import pandas as pd

from grid_bot.core.indicators import atr_series, resample_ohlcv

from . import config as C

REQUIRED = ("Time", "Open", "High", "Low", "Close", "Volume")


def daily_momentum_table(df_1h: pd.DataFrame) -> pd.DataFrame:
    """One row per complete UTC day (index = day 00:00).

    Columns: close, high, low, ret_1d, r_30d, r_90d, sigma_30d, sigma_90d (sample std, ddof = 1), sigma_ann (sigma_30d x sqrt(365)),
    z_30d, z_90d, m_score (0.5 z_30d + 0.5 z_90d), sma_100d, atr_14d (Wilder), warm_ready, is_sunday, eval_time (d 23:00),
    exec_time (d+1 00:00). A value is NaN until its window is full; z_* is NaN when its sigma is not > 0.
    """
    miss = [c for c in REQUIRED if c not in df_1h.columns]
    if miss:
        raise ValueError(f"missing columns: {miss}")
    h = df_1h.sort_values("Time").reset_index(drop=True)
    d1 = resample_ohlcv(h, "1d")
    out = pd.DataFrame(index=d1.index)
    close = d1["Close"].astype(float)
    out["close"], out["high"], out["low"] = close, d1["High"].astype(float), d1["Low"].astype(float)
    out["ret_1d"] = close / close.shift(1) - 1.0
    out["r_30d"] = close / close.shift(C.MOM_SHORT_DAYS) - 1.0
    out["r_90d"] = close / close.shift(C.MOM_LONG_DAYS) - 1.0
    out["sigma_30d"] = out["ret_1d"].rolling(C.MOM_SHORT_DAYS, min_periods=C.MOM_SHORT_DAYS).std(ddof=1)
    out["sigma_90d"] = out["ret_1d"].rolling(C.MOM_LONG_DAYS, min_periods=C.MOM_LONG_DAYS).std(ddof=1)
    out["sigma_ann"] = out["sigma_30d"] * np.sqrt(C.ANN_DAYS)
    s30, s90 = out["sigma_30d"].where(out["sigma_30d"] > 0), out["sigma_90d"].where(out["sigma_90d"] > 0)
    out["z_30d"] = out["r_30d"] / (s30 * np.sqrt(C.MOM_SHORT_DAYS))
    out["z_90d"] = out["r_90d"] / (s90 * np.sqrt(C.MOM_LONG_DAYS))
    out["m_score"] = C.MOM_WEIGHT_SHORT * out["z_30d"] + C.MOM_WEIGHT_LONG * out["z_90d"]
    out["sma_100d"] = close.rolling(C.SMA_DAYS, min_periods=C.SMA_DAYS).mean()
    out["atr_14d"] = atr_series(d1, C.ATR_DAYS)
    fin = np.isfinite(out[["m_score", "sma_100d", "sigma_ann", "atr_14d"]]).all(axis=1)
    out["warm_ready"] = (fin & (out["sigma_30d"] > 0) & (out["sigma_90d"] > 0)).astype(bool)
    out["is_sunday"] = out.index.day_of_week == C.REBALANCE_WEEKDAY
    out["eval_time"] = out.index + pd.Timedelta(hours=C.EVAL_HOUR_UTC)
    out["exec_time"] = out.index + pd.Timedelta(days=1)
    out.index.name = "day"
    return out
