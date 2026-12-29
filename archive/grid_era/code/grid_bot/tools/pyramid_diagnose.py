"""Pyramid grid R11 follow-up – diagnostics on the calibration data (selection set, not a live estimate).

Q1 drawdown attribution (base position vs grid orders) and the windows of the max drawdown;
Q2 whether ETH/BNB lagged hold X because of exposure carried through falls;
Q3 candidate fixes: lower X versus a trend exit (sell at a buy lock, re-enter at unlock), same stitched OOS windows.

    python -m grid_bot.tools.pyramid_diagnose --name pyramid-calibration [--workers 4] [--limit 0]
"""
from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from grid_bot.strategy.pyramid.config import PyramidConfig
from grid_bot.strategy.pyramid.metrics import curve_metrics, hold_curve
from grid_bot.strategy.pyramid.validation import run_window, stitch, stitched_metrics
from grid_bot.tools import pyramid_report as R

CAPITAL = 1000.0
REFS = {"W720_k2.5_K0.2": dict(w=720, k=2.5, k_buy=0.2, k_sell=0.2), "W168_k2.0_K0.2": dict(w=168, k=2.0, k_buy=0.2, k_sell=0.2)}
VARIANTS = {"x0.5 (calibrated)": dict(x=0.5), "x0.3": dict(x=0.3), "x0.2": dict(x=0.2), "x0.1": dict(x=0.1), "x0.0": dict(x=0.0),
            "exit grid, x0.5": dict(x=0.5, trend_exit="grid"), "exit all, x0.5": dict(x=0.5, trend_exit="all"),
            "exit grid, x0.3": dict(x=0.3, trend_exit="grid"), "exit all, x0.3": dict(x=0.3, trend_exit="all")}


# ---- pure helpers (tested) ------------------------------------------------------------------------------
def max_dd_interval(curve) -> tuple:
    """(peak index, trough index, depth as a fraction of the peak) of the deepest drawdown."""
    c = np.asarray(curve, float)
    peak = np.maximum.accumulate(c)
    dd = (peak - c) / np.where(peak > 0, peak, 1.0)
    j = int(np.argmax(dd))
    i = int(np.argmax(c[:j + 1])) if j > 0 else 0
    return i, j, float(dd[j])


def stitch_arrays(runs: list, capital: float = CAPITAL) -> dict:
    """Chain OOS windows; return per-bar equity, window id, price, scale, coins held, times (scale = level / capital)."""
    curve, times = stitch([r["curve"] for r in runs], [r["times"] for r in runs], capital)
    price, scale, wid, base, grid, join, state = [], [], [], [], [], [], []
    level = capital
    off = 0
    for k, r in enumerate(runs):
        n = len(r["curve"])
        price.append(r["close"])
        scale.append(np.full(n, level / capital))
        wid.append(np.full(n, k))
        base.append(r["rec"]["coin_base"])
        grid.append(r["rec"]["coin_grid"])
        state.append(r["rec"]["state"])
        j = np.zeros(n, bool)
        j[0] = True
        join.append(j)
        level = curve[off + n - 1]
        off += n
    cat = np.concatenate
    return {"equity": curve, "times": pd.DatetimeIndex(times), "price": cat(price), "scale": cat(scale), "wid": cat(wid),
            "coin_base": cat(base), "coin_grid": cat(grid), "join": cat(join), "state": cat(state)}


def attribution(a: dict, i0: int, i1: int) -> dict:
    """Split the equity change over bars (i0, i1] into price effect of base coin, of grid-lot coin, and trading residual.

    price effect of bar t = coin held at the previous close x (P_t - P_{t-1}) x window scale; the residual is realized spread,
    fees, slippage and the intrabar fill prices. Joins between windows carry no price move.
    """
    t = np.arange(i0 + 1, i1 + 1)
    ok = ~a["join"][t]
    dP = np.where(ok, a["price"][t] - a["price"][t - 1], 0.0)
    sc = a["scale"][t]
    pb = float(np.sum(a["coin_base"][t - 1] * dP * sc))
    pg = float(np.sum(a["coin_grid"][t - 1] * dP * sc))
    de = float(a["equity"][i1] - a["equity"][i0])
    return {"equity_change": de, "base_price": pb, "grid_price": pg, "trading": de - pb - pg}


def excess_decomposition(a: dict, x: float, fee: float = 0.001) -> dict:
    """Strategy minus hold X over the stitched windows: exposure effect in down bars / up bars, and the rest (trading, fees)."""
    hold_coin = np.concatenate([np.full(int((a["wid"] == k).sum()), x * CAPITAL / a["price"][a["wid"] == k][0] * (1 - fee)) for k in range(int(a["wid"].max()) + 1)])
    hold = np.concatenate([hold_curve(a["price"][a["wid"] == k], CAPITAL, x, fee) for k in range(int(a["wid"].max()) + 1)])
    t = np.arange(1, len(a["price"]))
    ok = ~a["join"][t]
    dP = np.where(ok, a["price"][t] - a["price"][t - 1], 0.0)
    ex = (a["coin_base"][t - 1] + a["coin_grid"][t - 1] - hold_coin[t - 1]) * dP * a["scale"][t]
    down, up = float(ex[dP < 0].sum()), float(ex[dP > 0].sum())
    # strategy end vs hold end, both chained on the same scale
    hs = stitch([hold_curve(a["price"][a["wid"] == k], CAPITAL, x, fee) for k in range(int(a["wid"].max()) + 1)],
                [a["times"][a["wid"] == k].to_numpy() for k in range(int(a["wid"].max()) + 1)], CAPITAL)[0]
    excess = float(a["equity"][-1] - hs[-1])
    mv = a["equity"] * 0 + (a["coin_base"] + a["coin_grid"]) * a["price"] * a["scale"]
    dn_bars = np.concatenate([[False], (a["price"][1:] < a["price"][:-1]) & ~a["join"][1:]])
    s_frac = float(np.mean(mv[dn_bars] / a["equity"][dn_bars])) if dn_bars.any() else 0.0
    h_frac = float(np.mean((hold_coin[dn_bars] * a["price"][dn_bars] * a["scale"][dn_bars]) / hs[dn_bars])) if dn_bars.any() else 0.0
    rolling_max = pd.Series(a["price"]).rolling(720, min_periods=1).max().to_numpy()
    mkt_dd = a["price"] < 0.85 * rolling_max
    grid_in_dd = float(np.mean((a["coin_grid"] > 1e-12)[mkt_dd])) if mkt_dd.any() else 0.0
    return {"excess": excess, "exposure_down": down, "exposure_up": up, "other": excess - down - up,
            "strategy_exposure_in_down_bars": s_frac, "hold_exposure_in_down_bars": h_frac,
            "share_bars_market_drawdown": float(mkt_dd.mean()), "share_of_those_with_grid_inventory": grid_in_dd,
            "strategy_end": float(a["equity"][-1]), "hold_end": float(hs[-1])}


def q1_row(a: dict) -> dict:
    i, j, depth = max_dd_interval(a["equity"])
    at = attribution(a, i, j)
    hi, hj, hdepth = max_dd_interval(hold_curve_stitched(a))
    return {"depth": depth, "peak_time": str(a["times"][i]), "trough_time": str(a["times"][j]),
            "windows": [int(a["wid"][i]), int(a["wid"][j])], "peak_equity": float(a["equity"][i]), "trough_equity": float(a["equity"][j]),
            **at, "hold_depth": hdepth, "hold_peak_time": str(a["times"][hi]), "hold_trough_time": str(a["times"][hj])}


def hold_curve_stitched(a: dict, x: float = 0.5) -> np.ndarray:
    ks = range(int(a["wid"].max()) + 1)
    return stitch([hold_curve(a["price"][a["wid"] == k], CAPITAL, x) for k in ks], [a["times"][a["wid"] == k].to_numpy() for k in ks], CAPITAL)[0]


# ---- jobs ------------------------------------------------------------------------------------------------
def _job(args):
    symbol, path, label, ref, kw, windows, record = args
    df, cfg = R._cached(path), PyramidConfig(**{**REFS[ref], **kw})
    runs = [run_window(df, symbol, cfg, w["oos_start"], w["oos_end"], record=record) for w in windows]
    st = stitched_metrics(runs, CAPITAL)
    hs = stitch([hold_curve(r["close"], CAPITAL, cfg.x) for r in runs], [r["times"] for r in runs], CAPITAL)
    hold = curve_metrics(hs[0], pd.DatetimeIndex(hs[1]), CAPITAL)
    out = {"symbol": symbol, "label": label, "ref": ref, "metrics": st, "hold": hold,
           "max_gap": max(abs(r["metrics"]["cashflow_gap"]) for r in runs)}
    if record:
        out["arrays"] = stitch_arrays(runs)
    return out


def run_all(symbols: List[str], windows: list, workers: int = 4) -> List[Dict[str, Any]]:
    jobs = [(s, R.csv_path(s), label, ref, kw, windows, label == "x0.5 (calibrated)")
            for ref in REFS for label, kw in VARIANTS.items() for s in symbols]
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            return list(ex.map(_job, jobs, chunksize=1))
    return [_job(j) for j in jobs]


def _f(v, d=1):
    return f"{v:.{d}%}"


def report(res: List[Dict[str, Any]], symbols: List[str], windows: list) -> tuple:
    md = ["# Pyramid calibration follow-up: diagnostics for a revised PLAN", "",
          "Calibration data only (selection set). No setting was chosen and nothing here is a live estimate. Reference settings: "
          "W720_k2.5_K0.2 (best mean OOS return) and W168_k2.0_K0.2 (typical). Stitched OOS windows of the R11 study "
          f"({len(windows)} windows), 1,000 USDT per window.", ""]
    js: Dict[str, Any] = {"q1": {}, "q2": {}, "q3": {}}
    base = {(r["ref"], r["symbol"]): r for r in res if r["label"] == "x0.5 (calibrated)"}
    md += ["## Q1. Max drawdown: where and what caused it", "",
           "Price effect = coin held at the previous close × price change (split: base position vs grid lots); trading = realized spread, fees, slippage.", "",
           "| setting | coin | max DD | peak → trough | windows | change | base price | grid price | trading | grid share of price loss | hold X DD |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for ref in REFS:
        for s in symbols:
            q = q1_row(base[(ref, s)]["arrays"])
            js["q1"][f"{ref}/{s}"] = q
            loss = q["base_price"] + q["grid_price"]
            share = q["grid_price"] / loss if loss < 0 else float("nan")
            md.append(f"| {ref} | {s} | {_f(q['depth'])} | {q['peak_time'][:10]} → {q['trough_time'][:10]} | {q['windows'][0]}–{q['windows'][1]} | "
                      f"{q['equity_change']:.0f} | {q['base_price']:.0f} | {q['grid_price']:.0f} | {q['trading']:.0f} | {share:.0%} | {_f(q['hold_depth'])} ({q['hold_peak_time'][:10]} → {q['hold_trough_time'][:10]}) |")
    md += ["", "## Q2. Why ETH and BNB lagged hold X", "",
           "Excess = strategy end − hold X end. Exposure effect = (coin held − hold X coin) × price change, split by falling and rising bars. "
           "Market drawdown bars = close more than 15% below its 30-day high.", "",
           "| setting | coin | strategy end | hold X end | excess | exposure in down bars | exposure in up bars | other (trading, fees) | coin share of equity in down bars (strategy / hold X) | grid inventory held in market-drawdown bars |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for ref in REFS:
        for s in symbols:
            e = excess_decomposition(base[(ref, s)]["arrays"], 0.5)
            js["q2"][f"{ref}/{s}"] = e
            md.append(f"| {ref} | {s} | {e['strategy_end']:.0f} | {e['hold_end']:.0f} | {e['excess']:.0f} | {e['exposure_down']:.0f} | {e['exposure_up']:.0f} | {e['other']:.0f} | "
                      f"{e['strategy_exposure_in_down_bars']:.0%} / {e['hold_exposure_in_down_bars']:.0%} | {e['share_of_those_with_grid_inventory']:.0%} |")
    md += ["", "## Q3. Lower X versus trend exit (same windows, same settings)", "",
           "Trend exit: at a buy lock (ADX_4h ≥ 25 rising with −DI > +DI, or D_ATR < −2.5) sell the grid lots (`grid`) or lots and base (`all`) at the close "
           "with taker fee and bulk slippage, stay flat, re-enter when the lock ends (S0 rebuilds the base). Targets: equity MDD < 30% and DDR < 3.5 (n/a counts as pass).", ""]
    for ref in REFS:
        md += [f"### {ref}", "", "| variant | " + " | ".join(f"{s} return / MDD / DDR" for s in symbols) + " | coins MDD<30% | coins DDR<3.5 | mean return | hold X MDD (same x) |", "|---|" + "---|" * (len(symbols) + 4)]
        for label in VARIANTS:
            rows = {r["symbol"]: r for r in res if r["ref"] == ref and r["label"] == label}
            cells, n_mdd, n_ddr, rets, holds = [], 0, 0, [], []
            for s in symbols:
                m = rows[s]["metrics"]
                ok_mdd = m["eq_mdd"] < 0.30
                ok_ddr = m["ddr"] is None or m["ddr"] < 3.5
                n_mdd += ok_mdd
                n_ddr += ok_ddr
                rets.append(m["return_pct"])
                holds.append(rows[s]["hold"]["eq_mdd"])
                cells.append(f"{m['return_pct']:.0f}% / {_f(m['eq_mdd'], 0)} / {'n/a' if m['ddr'] is None else format(m['ddr'], '.1f')}")
                js["q3"][f"{ref}/{label}/{s}"] = {"return_pct": m["return_pct"], "eq_mdd": m["eq_mdd"], "bal_mdd": m["bal_mdd"], "ddr": m["ddr"],
                                                  "profit_factor": m["profit_factor"], "sharpe": m["sharpe"], "hold_eq_mdd": rows[s]["hold"]["eq_mdd"],
                                                  "pct_frozen": m["pct_frozen"], "gap": rows[s]["max_gap"]}
            md.append(f"| {label} | " + " | ".join(cells) + f" | {n_mdd}/3 | {n_ddr}/3 | {sum(rets) / len(rets):.1f}% | " + " / ".join(f"{h:.0%}" for h in holds) + " |")
        md.append("")
    return "\n".join(md) + "\n", js


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--name", default="pyramid-calibration")
    ap.add_argument("--symbols", nargs="+", default=["BTCUSDT", "ETHUSDT", "BNBUSDT"])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    windows = R.data_windows(a.symbols)
    windows = windows[:a.limit] if a.limit else windows
    res = run_all(a.symbols, windows, a.workers)
    md, js = report(res, a.symbols, windows)
    out = os.path.join("reports", a.name)
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "diagnostics.md"), "w").write(md)
    js["max_gap"] = max(r["max_gap"] for r in res)
    json.dump(js, open(os.path.join(out, "diagnostics.json"), "w"), indent=2, default=float)
    print(md)


if __name__ == "__main__":
    main()
