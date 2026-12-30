"""channel_v1 R1 - causal indicators and entry signals (spec sections 2-3, decisions D1-D8 in .kiro/specs/channel-v1-study).
Input: 1h frame with Time (bar open, naive UTC), Open, High, Low, Close, Volume. Only complete days / complete 4h blocks exist.
"""
import numpy as np
import pandas as pd
from grid_bot.core.indicators import resample_ohlcv, wilder_series
from grid_bot.strategy.trend_v1.indicators import daily_table as trend_daily_table
from .config import ChannelV1Config


def ema_series(x, n: int) -> np.ndarray:
    """EMA seeded with the mean of the first n values (index n-1), alpha = 2/(n+1). NaN before the seed."""
    x = np.asarray(x, dtype=float)
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    a = 2.0 / (n + 1)
    out[n - 1] = x[:n].mean()
    for i in range(n, len(x)):
        out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out


def adx_series(high, low, close, n: int = 14) -> np.ndarray:
    """Wilder ADX (D2). Row 0 has no movement; smoothing seeds with the mean of the first n valid values."""
    h, l, c = (np.asarray(v, dtype=float) for v in (high, low, close))
    m = len(h)
    tr, pdm, mdm = (np.full(m, np.nan) for _ in range(3))
    if m > 1:
        up, dn = h[1:] - h[:-1], l[:-1] - l[1:]
        pdm[1:] = np.where((up > dn) & (up > 0), up, 0.0)
        mdm[1:] = np.where((dn > up) & (dn > 0), dn, 0.0)
        tr[1:] = np.maximum.reduce([h[1:] - l[1:], np.abs(h[1:] - c[:-1]), np.abs(l[1:] - c[:-1])])
    s_tr, s_p, s_m = wilder_series(tr, n), wilder_series(pdm, n), wilder_series(mdm, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        pdi, mdi = 100 * s_p / s_tr, 100 * s_m / s_tr
        den = pdi + mdi
        dx = np.where(den == 0, 0.0, 100 * np.abs(pdi - mdi) / den)
    dx = np.where(np.isnan(s_tr), np.nan, dx)
    return wilder_series(dx, n)


def rsi_series(close, n: int = 14) -> np.ndarray:
    """Wilder RSI (D3). First value at index n. 100 if no losses and some gains, 50 if flat."""
    c = np.asarray(close, dtype=float)
    out = np.full(len(c), np.nan)
    if len(c) <= n:
        return out
    ch = np.r_[np.nan, np.diff(c)]
    g, l = np.where(np.isnan(ch), np.nan, np.maximum(ch, 0.0)), np.where(np.isnan(ch), np.nan, np.maximum(-ch, 0.0))
    ag, al = wilder_series(g, n), wilder_series(l, n)
    with np.errstate(invalid="ignore", divide="ignore"):
        rs = ag / al
        r = 100 - 100 / (1 + rs)
    r = np.where(al == 0, np.where(ag > 0, 100.0, 50.0), r)
    return np.where(np.isnan(ag), np.nan, r)


def daily_table(df_1h: pd.DataFrame, cfg: ChannelV1Config = None) -> pd.DataFrame:
    """One row per complete UTC day: trend_v1 columns (bit-for-bit) plus Keltner, ADX, RSI, W_half and regime_ok."""
    cfg = cfg or ChannelV1Config()
    out = trend_daily_table(df_1h).drop(columns=["l_10d_prev", "entry_signal"])
    c = out["close"].to_numpy(float)
    out["ema_20d"] = ema_series(c, cfg.kc_ema_days)
    out["kc_mid"] = out["ema_20d"]
    out["kc_lower"] = out["ema_20d"] - cfg.kc_mult_lower * out["atr_14d"]
    out["kc_upper"] = out["ema_20d"] + cfg.kc_mult_lower * out["atr_14d"]
    out["tp2_d"] = out["ema_20d"] + cfg.kc_mult_tp2 * out["atr_14d"]
    out["w_half"] = (out["kc_mid"] - out["kc_lower"]) / out["kc_lower"]
    out["adx_14d"] = adx_series(out["high"], out["low"], out["close"], cfg.adx_period_days)
    out["rsi_14"] = rsi_series(c, cfg.rsi_period)
    out["regime_ok"] = ((out["close"] > out["sma_120d"]) & (out["close"] <= out["h_20d_prev"])
                        & (out["er_14d"] <= cfg.er_max_threshold)
                        & (out["adx_14d"] < cfg.adx_max_threshold)
                        & (out["w_half"] >= cfg.min_half_width_pct) & (out["w_half"] <= cfg.max_half_width_pct)).astype(bool)
    out["close_time"] = out.index + pd.Timedelta(hours=24)       # moment the day is known
    return out


def bars_4h(df_1h: pd.DataFrame, cfg: ChannelV1Config = None) -> pd.DataFrame:
    """One row per complete UTC 4h block (index = block open); RSI on 4h closes; close_time = open + 4h."""
    cfg = cfg or ChannelV1Config()
    h = df_1h.sort_values("Time").reset_index(drop=True)
    b = resample_ohlcv(h, "4h")
    out = pd.DataFrame({"high": b["High"], "low": b["Low"], "close": b["Close"]}, index=b.index)
    out["rsi_14"] = rsi_series(out["close"].to_numpy(float), cfg.rsi_period)
    out["close_time"] = out.index + pd.Timedelta(hours=4)
    out.index.name = "bar"
    return out


def signal_table(df_1h: pd.DataFrame, cfg: ChannelV1Config, daily: pd.DataFrame = None) -> pd.DataFrame:
    """Entry signals indexed by execution time (the 1h open that follows the trigger bar close).
    Columns: day, kc_mid, kc_lower, atr, tp2_d, h20, close, sweep_low (min(L_tau, L_tau-1)), discount. NaN comparisons never signal.
    """
    dly = daily if daily is not None else daily_table(df_1h, cfg)
    if cfg.mode == "1D_PURE":
        t = pd.DataFrame({"low": dly["low"], "close": dly["close"], "rsi": dly["rsi_14"],
                          "close_time": dly["close_time"], "day": dly.index}, index=dly.index)
        t["low_prev"], t["rsi_prev"] = t["low"].shift(1), t["rsi"].shift(1)
        lv = dly.copy()
    else:
        b = bars_4h(df_1h, cfg)
        t = pd.DataFrame({"low": b["low"], "close": b["close"], "rsi": b["rsi_14"], "close_time": b["close_time"]},
                         index=b.index)
        t["low_prev"], t["rsi_prev"] = t["low"].shift(1), t["rsi"].shift(1)
        avail = dly.reset_index().rename(columns={"day": "day_idx"})
        t = pd.merge_asof(t.reset_index().sort_values("close_time"), avail.sort_values("close_time"),
                          on="close_time", direction="backward", suffixes=("", "_d")).set_index("bar")
        t["day"] = t["day_idx"]
        lv = t.rename(columns={"low": "low", "close": "close"})
        lv = lv.assign(kc_mid=t["kc_mid"], kc_lower=t["kc_lower"], atr_14d=t["atr_14d"], tp2_d=t["tp2_d"],
                       h_20d_prev=t["h_20d_prev"], regime_ok=t["regime_ok"])
    lo, cl = t["low"].to_numpy(float), t["close"].to_numpy(float)
    kl, km = lv["kc_lower"].to_numpy(float), lv["kc_mid"].to_numpy(float)
    atr, h20 = lv["atr_14d"].to_numpy(float), lv["h_20d_prev"].to_numpy(float)
    with np.errstate(invalid="ignore"):
        sweep_low = np.minimum(lo, t["low_prev"].to_numpy(float))
        sweep = sweep_low <= kl
        reclaim = (cl > kl) & (cl < km)
        oversold = np.minimum(t["rsi"].to_numpy(float), t["rsi_prev"].to_numpy(float)) < cfg.rsi_oversold_max
        nocoll = cl <= h20
    sig = (sweep & reclaim & oversold & nocoll & lv["regime_ok"].to_numpy(bool)
           & ~np.isnan([kl, km, atr, h20]).any(axis=0))
    out = pd.DataFrame({"day": t["day"].to_numpy(), "kc_mid": km, "kc_lower": kl, "atr": atr,
                        "tp2_d": lv["tp2_d"].to_numpy(float), "h20": h20, "close": cl, "sweep_low": sweep_low,
                        "discount": (km - cl) / atr}, index=pd.DatetimeIndex(t["close_time"].to_numpy()))
    out.index.name = "exec_time"
    return out[sig]
