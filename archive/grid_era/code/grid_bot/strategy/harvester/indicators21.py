"""Harvester v2.1 indicators (user decisions 1 and 2, 2026-12-25).

D_ATR = (Close - VWAP_7d) / ATR_1d (as v1 / v2.0) with VWAP_7d = sum(P_typ x V_quote) / sum(V_quote) over 168 hourly bars,
P_typ = (H + L + C) / 3. This differs from the manual's primary VWAP (sum V_quote / sum V_coin, used by the v2.0 path): hours are
weighted by quote turnover, so it sits slightly above the exact average cost. The v2.0 path is untouched.
"""
from typing import Dict

import numpy as np
import pandas as pd

from grid_bot.strategy.pyramid.indicators import VWAP_WEEK_HOURS, compute_indicators

from .config import HarvesterConfig


def vwap_typ_quote(df: pd.DataFrame, w: int = VWAP_WEEK_HOURS) -> pd.Series:
    """sum(P_typ x V_quote) / sum(V_quote) over the last w hourly bars (needs a QuoteVolume column)."""
    if "QuoteVolume" not in df.columns:
        raise ValueError("v2.1 VWAP needs the QuoteVolume column")
    tp = (df["High"] + df["Low"] + df["Close"]) / 3.0
    q = df["QuoteVolume"].astype(float)
    return (tp * q).rolling(w, min_periods=w).sum() / q.rolling(w, min_periods=w).sum()


def indicators_v21(df: pd.DataFrame) -> pd.DataFrame:
    """compute_indicators with vwap_168 and d_atr replaced by the v2.1 definitions (every other column identical)."""
    df = df.sort_values("Time").reset_index(drop=True)
    ind = compute_indicators(df)
    v = vwap_typ_quote(df).to_numpy()
    ind["vwap_168"] = v
    ind["d_atr"] = (df["Close"].to_numpy(float) - v) / ind["atr_1d"].to_numpy(float)
    return ind


def indicators_for(cfg: HarvesterConfig, df: pd.DataFrame) -> pd.DataFrame:
    """Indicator frame of the config's version: v2.0 = compute_indicators, v2.1 = indicators_v21."""
    if cfg.version == "2.1":
        return indicators_v21(df)
    return compute_indicators(df.sort_values("Time").reset_index(drop=True))


def zone_diff(d_old, d_new, lo: float = -2.2, hi: float = 0.0, mask=None) -> Dict[str, float]:
    """Difference of two D_ATR series: mean and 99th percentile of |delta| and the share of bars whose entry-zone membership differs."""
    a, b = np.asarray(d_old, float), np.asarray(d_new, float)
    ok = ~(np.isnan(a) | np.isnan(b))
    if mask is not None:
        ok &= np.asarray(mask, bool)
    a, b = a[ok], b[ok]
    delta = np.abs(b - a)
    ina, inb = (a >= lo) & (a <= hi), (b >= lo) & (b <= hi)
    return {"bars": int(ok.sum()), "mean_abs": float(delta.mean()), "p99_abs": float(np.percentile(delta, 99)), "max_abs": float(delta.max()),
            "zone_old": float(ina.mean()), "zone_new": float(inb.mean()), "zone_changed": float((ina != inb).mean()),
            "entered": float((~ina & inb).mean()), "left": float((ina & ~inb).mean())}
