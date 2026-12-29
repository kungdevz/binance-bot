"""Pyramid grid R3 – indicators: UTC resampling, VWAP, Wilder ATR, DMI/ADX, NATR_w, D_ATR.

Input: 1h frame with columns Time (bar open, UTC), Open, High, Low, Close, Volume and optionally QuoteVolume.
Higher-timeframe values become visible only after their bar closes (no look-ahead).
"""
import math

import numpy as np
import pandas as pd

N = 14
VWAP_WEEK_HOURS = 168
SQRT7 = math.sqrt(7)


# ---- single-step functions (tested directly against manual Case 1) ----
def tr_step(h: float, l: float, c_prev: float) -> float:
    return max(h - l, abs(h - c_prev), abs(l - c_prev))


def wilder_step(prev: float, x: float, n: int = N) -> float:
    return ((n - 1) * prev + x) / n


def dm_step(h: float, l: float, h_prev: float, l_prev: float) -> tuple[float, float]:
    """Return (+DM, -DM) per manual section 2.3."""
    up, down = h - h_prev, l_prev - l
    plus = up if (up > down and up > 0) else 0.0
    minus = down if (down > up and down > 0) else 0.0
    return plus, minus


def dx(plus_di: float, minus_di: float) -> float:
    s = plus_di + minus_di
    return 0.0 if s == 0 else 100.0 * abs(plus_di - minus_di) / s


# ---- series helpers ----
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


def dmi_adx(df: pd.DataFrame, n: int = N) -> pd.DataFrame:
    """+DI, -DI, ADX on a bar frame (use 4h bars)."""
    h, l = df["High"].to_numpy(float), df["Low"].to_numpy(float)
    size = len(df)
    pdm, mdm = np.full(size, np.nan), np.full(size, np.nan)
    for i in range(1, size):
        pdm[i], mdm[i] = dm_step(h[i], l[i], h[i - 1], l[i - 1])
    atr = atr_series(df, n)
    spdm, smdm = wilder_series(pdm, n), wilder_series(mdm, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        pdi, mdi = 100 * spdm / atr, 100 * smdm / atr
    dxs = np.array([np.nan if np.isnan(a) or np.isnan(b) else dx(a, b) for a, b in zip(pdi, mdi)])
    return pd.DataFrame({"plus_di": pdi, "minus_di": mdi, "adx": wilder_series(dxs, n)}, index=df.index)


def vwap(df: pd.DataFrame, w: int) -> pd.Series:
    """VWAP over the last w hourly bars. Typical-price fallback where QuoteVolume is missing."""
    vol = df["Volume"].astype(float)
    tp = (df["High"] + df["Low"] + df["Close"]) / 3.0
    if "QuoteVolume" in df.columns:
        notional = df["QuoteVolume"].astype(float)
        notional = notional.where(notional.notna(), tp * vol)
    else:
        notional = tp * vol
    num = notional.rolling(w, min_periods=w).sum()
    den = vol.rolling(w, min_periods=w).sum()
    return num / den


def resample_ohlcv(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    """Resample 1h bars to '4h' or '1d' (UTC aligned). Incomplete bars are dropped. Index = bar open time."""
    hours = {"4h": 4, "1d": 24}[rule]
    x = df.set_index("Time")
    g = x.resample(rule, label="left", closed="left")
    out = g.agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
    count = g["Close"].count()
    return out[count == hours]


def _visible(series: pd.Series | pd.DataFrame, hours: int, index: pd.Index):
    """Shift a higher-timeframe series to its first usable 1h row (close time <= t + 1h), then forward-fill."""
    s = series.copy()
    s.index = s.index + pd.Timedelta(hours=hours - 1)
    return s.reindex(s.index.union(index)).ffill().reindex(index)


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """All R3 indicators, indexed by 1h open time."""
    df = df.sort_values("Time").reset_index(drop=True)
    idx = pd.DatetimeIndex(df["Time"])
    h4, d1 = resample_ohlcv(df, "4h"), resample_ohlcv(df, "1d")

    a4 = pd.Series(atr_series(h4), index=h4.index)
    a1d = pd.Series(atr_series(d1), index=d1.index)
    dm = dmi_adx(h4)
    dm["atr_4h"] = a4
    dm["adx_prev"], dm["adx_prev2"] = dm["adx"].shift(1), dm["adx"].shift(2)
    dm["atr_4h_mean50"] = a4.rolling(50, min_periods=50).mean()

    out = pd.DataFrame(index=idx)
    out = out.join(_visible(dm, 4, idx))
    out["atr_1d"] = _visible(a1d, 24, idx)
    h1 = df.set_index("Time")
    out["atr_1h"] = atr_series(h1.reset_index())
    out["vwap_168"] = vwap(h1, VWAP_WEEK_HOURS).to_numpy()
    out["natr_w"] = out["atr_1d"] * SQRT7 / out["vwap_168"]
    out["d_atr"] = (h1["Close"].to_numpy(float) - out["vwap_168"]) / out["atr_1d"]
    out.index.name = "Time"
    return out
