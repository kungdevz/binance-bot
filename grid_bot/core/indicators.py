"""Shared price-frame helpers: Wilder smoothing, true range, ATR and UTC resampling of 1h bars.

Promoted unchanged from the archived Pyramid package (`archive/grid_era/code/grid_bot/strategy/pyramid/indicators.py`) so that
active code has no import from `archive/`. Input frames have columns Time (bar open, naive UTC), Open, High, Low, Close, Volume.
"""
import numpy as np
import pandas as pd

N = 14


def wilder_step(prev: float, x: float, n: int = N) -> float:
    return ((n - 1) * prev + x) / n


def wilder_series(x: np.ndarray, n: int = N) -> np.ndarray:
    """Wilder smoothing seeded with the mean of the first n valid values. NaN before the seed."""
    x = np.asarray(x, dtype=float)
    out = np.full(len(x), np.nan)
    valid = np.flatnonzero(~np.isnan(x))
    if len(valid) < n:
        return out
    start = valid[0]
    seed_end = start + n - 1
    out[seed_end] = x[start:seed_end + 1].mean()
    for i in range(seed_end + 1, len(x)):
        out[i] = wilder_step(out[i - 1], x[i], n)
    return out


def true_range(df: pd.DataFrame) -> np.ndarray:
    h, l, c = df["High"].to_numpy(float), df["Low"].to_numpy(float), df["Close"].to_numpy(float)
    tr = np.full(len(df), np.nan)
    if len(df) > 1:
        tr[1:] = np.maximum.reduce([h[1:] - l[1:], np.abs(h[1:] - c[:-1]), np.abs(l[1:] - c[:-1])])
    return tr


def atr_series(df: pd.DataFrame, n: int = N) -> np.ndarray:
    return wilder_series(true_range(df), n)


def resample_ohlcv(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    """Resample 1h bars to '4h' or '1d' (UTC aligned). Incomplete bars are dropped. Index = bar open time."""
    hours = {"4h": 4, "1d": 24}[rule]
    x = df.set_index("Time")
    g = x.resample(rule, label="left", closed="left")
    out = g.agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
    count = g["Close"].count()
    return out[count == hours]
