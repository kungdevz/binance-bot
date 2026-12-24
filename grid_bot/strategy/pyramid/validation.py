"""Pyramid grid R10 – validation: walk-forward windows, stitching, WFE, adaptive variant, stress runs.

Windows (UTC calendar months): train [s, s+6mo), OOS [s+6mo+7d, s+8mo), next s = s+2mo. Every run starts with fresh capital
and a 100-day warm-up that is never scored. The stitched OOS result is a *selection set*, not a live estimate.
"""
import math
from typing import Optional

import numpy as np
import pandas as pd

from .config import PyramidConfig
from .metrics import compute_metrics, curve_metrics, hold_curve, metrics_from_parts, regime_mix, score_settings
from .session import run_backtest

WARMUP_DAYS = 100


def make_windows(data_start, data_end, train_months: int = 6, oos_months: int = 2, step_months: int = 2,
                 embargo_days: int = 7, first_start=None) -> list:
    """Windows whose OOS end is <= data_end (exclusive end of the data). Dates are calendar-month offsets."""
    s0 = pd.Timestamp(first_start if first_start is not None else data_start)
    out, i = [], 0
    while True:
        s = s0 + pd.DateOffset(months=step_months * i)
        train_end = s + pd.DateOffset(months=train_months)
        oos_start = train_end + pd.Timedelta(days=embargo_days)
        oos_end = s + pd.DateOffset(months=train_months + oos_months)
        if oos_end > pd.Timestamp(data_end):
            break
        out.append({"i": i, "train_start": s, "train_end": train_end, "oos_start": oos_start, "oos_end": oos_end})
        i += 1
    return out


def windows_table(windows: list) -> str:
    lines = ["| # | train start | train end | OOS start | OOS end | OOS days |", "|---|---|---|---|---|---|"]
    for w in windows:
        lines.append(f"| {w['i']} | {w['train_start']:%Y-%m-%d} | {w['train_end']:%Y-%m-%d} | {w['oos_start']:%Y-%m-%d} | "
                     f"{w['oos_end']:%Y-%m-%d} | {(w['oos_end'] - w['oos_start']).days} |")
    return "\n".join(lines) + "\n"


def run_window(df: pd.DataFrame, symbol: str, cfg: PyramidConfig, start, end, record: bool = False, perp=None, funding=None) -> dict:
    """One fresh-capital run scored on [start, end). The 100 days before `start` only warm up the indicators."""
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    t = df["Time"]
    sl = df[(t >= start - pd.Timedelta(days=WARMUP_DAYS)) & (t < end)].reset_index(drop=True)
    r = run_backtest(sl, cfg, symbol, start_time=start, record=record, perp=perp, funding=funding)
    eq = r["equity"][r["start"]:]
    m = compute_metrics(r, cfg.capital)
    s, i0 = r["session"], r["start"]
    return {"ret": float(eq[-1] / cfg.capital - 1), "days": (len(eq) - 1) / 24.0, "metrics": m, "curve": eq,
            "times": sl["Time"].to_numpy()[i0:], "first_scored": sl["Time"].iloc[i0],
            "sales": [(t - i0, x) for t, x in s.sales_log if t >= i0], "fees": s.fees_total(), "slippage": s.slippage_total(),
            "adx": np.asarray(r["adx"])[i0:], "close": sl["Close"].to_numpy(float)[i0:],
            "rec": None if r["rec"] is None else {k: v[i0:] for k, v in r["rec"].items()}}


def annualize(ret: float, days: float) -> float:
    if days <= 0 or ret <= -1:
        return -1.0
    return float((1 + ret) ** (365.0 / days) - 1)


def wfe(oos_ann: float, train_ann: float) -> Optional[float]:
    """Walk-forward efficiency in percent; None (n/a) when the train return is not positive."""
    return None if train_ann <= 0 else oos_ann / train_ann * 100.0


def stitch(curves: list, times: list, capital: float) -> tuple:
    """Chain window curves (each starts at fresh capital) into one curve that continues from the previous end."""
    out, level, tt = [], capital, []
    for c, t in zip(curves, times):
        c = np.asarray(c, float)
        out.append(c / capital * level)   # each window starts from fresh capital; a start cost (hold-X entry fee) is kept
        level = out[-1][-1]
        tt.append(np.asarray(t))
    return (np.concatenate(out), np.concatenate(tt)) if out else (np.array([capital]), np.array([], dtype="datetime64[ns]"))


def stitched_metrics(runs: list, capital: float) -> dict:
    """Full §8.2 metrics of the chained OOS windows. Sales, fees and slippage are scaled like the equity (compounding)."""
    curve, times = stitch([r["curve"] for r in runs], [r["times"] for r in runs], capital)
    sales, fees, slip, adx, offset, level = [], 0.0, 0.0, [], 0, capital
    for r in runs:
        scale = level / capital
        sales += [(offset + t, x * scale) for t, x in r["sales"]]
        fees += r["fees"] * scale
        slip += r["slippage"] * scale
        adx.append(r["adx"])
        level = curve[offset + len(r["curve"]) - 1]
        offset += len(r["curve"])
    n = [len(r["curve"]) for r in runs]
    ms = [r["metrics"] for r in runs]
    w = lambda k: float(sum(m[k] * x for m, x in zip(ms, n)) / sum(n))  # noqa: E731
    counters = {"lock_activations": sum(m["lock_activations"] for m in ms), "pct_time_s1": w("pct_time_s1"),
                "upper_resets": sum(m["upper_resets"] for m in ms), "lower_resets": sum(m["lower_resets"] for m in ms),
                "returns": sum(m["returns"] for m in ms), "pct_frozen": w("pct_frozen"),
                "trend_exits": sum(m["trend_exits"] for m in ms), "pct_exited": w("pct_exited"),
                "s0_timeouts": sum(m["s0_timeouts"] for m in ms), "config_hash": ms[0]["config_hash"],
                "cashflow_gap": max(abs(m["cashflow_gap"]) for m in ms)}
    tm = pd.DatetimeIndex(times)
    return metrics_from_parts(curve, tm, sales, fees, slip, capital, counters, regime_mix(np.concatenate(adx), tm, 0))


def stitched_benchmark(runs: list, capital: float, x: float, taker_fee: float = 0.001) -> dict:
    """Hold X (or buy-and-hold with x = 1) over the same OOS windows, each with fresh capital, chained like the strategy."""
    curves = [hold_curve(r["close"], capital, x, taker_fee) for r in runs]
    curve, times = stitch(curves, [r["times"] for r in runs], capital)
    return curve_metrics(curve, pd.DatetimeIndex(times), capital)


def window_stats(rets: list) -> dict:
    a = np.asarray(rets, float)
    return {"n": len(a), "mean": float(a.mean()) if len(a) else 0.0, "worst": float(a.min()) if len(a) else 0.0,
            "share_positive": float((a > 0).mean()) if len(a) else 0.0}


def evaluate_setting(per_window: list, capital: float) -> dict:
    """per_window: [{"train": run_window out, "oos": run_window out}] for one setting and coin."""
    oos = [w["oos"] for w in per_window]
    curve, times = stitch([o["curve"] for o in oos], [o["times"] for o in oos], capital)
    st = curve_metrics(curve, pd.DatetimeIndex(times), capital) if len(times) else {}
    oos_ann = annualize(float(curve[-1] / capital - 1), sum(o["days"] for o in oos))
    train_anns = [annualize(w["train"]["ret"], w["train"]["days"]) for w in per_window]
    train_ann = float(np.mean(train_anns)) if train_anns else 0.0     # overlap-safe stand-in for a stitched train return
    return {"windows": [{"i": i, "train_ret": w["train"]["ret"], "oos_ret": w["oos"]["ret"]} for i, w in enumerate(per_window)],
            "oos_stats": window_stats([o["ret"] for o in oos]), "stitched": st, "oos_ann": oos_ann, "train_ann": train_ann,
            "wfe": wfe(oos_ann, train_ann), "stitched_curve": curve, "stitched_times": times}


def adaptive(train_metrics: dict, oos_rets: dict, oos_days: list) -> dict:
    """Best rubric setting on each train window, run on the next OOS window.

    train_metrics: {window: {setting: {coin: metrics}}}; oos_rets: {setting: {coin: [ret per window]}}.
    A window where every setting is auto-rejected stays in cash (return 0). Reported, not used for the winner.
    """
    picks, rets = [], {}
    for w in sorted(train_metrics):
        sc = score_settings(train_metrics[w])
        win = sc["winner"]
        picks.append(win)
        for coin in next(iter(oos_rets.values())):
            rets.setdefault(coin, []).append(0.0 if win is None else oos_rets[win][coin][w])
    out = {"picks": picks, "cash_windows": sum(p is None for p in picks), "coins": {}}
    days = float(sum(oos_days))
    for coin, r in rets.items():
        total = float(np.prod([1 + x for x in r]) - 1)
        out["coins"][coin] = {"window_returns": r, "total_return": total, "annualized": annualize(total, days)}
    return out


def stress_configs(base: dict, w: int) -> dict:
    """Stress variants of one setting: W +/- 15%, 1.5x fees and slippage, adverse path."""
    return {"base": base, "w_minus": {**base, "w": round(w * 0.85)}, "w_plus": {**base, "w": round(w * 1.15)},
            "cost_1.5x": {**base, "cost_mult": 1.5}, "adverse": {**base, "adverse_path": True}}


def cost_pass(m: dict) -> bool:
    """Manual §8.3 pass test at 1.5x costs: profit factor > 1.5 and positive mean weekly net cash flow."""
    return bool(m["profit_factor"] > 1.5 and m["weekly_yield"] > 0)
