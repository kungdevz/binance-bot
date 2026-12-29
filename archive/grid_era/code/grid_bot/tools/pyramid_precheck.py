"""Pyramid grid R11 follow-up – three pre-PLAN checks on the calibration data (selection set, not a live estimate).

1. When the max drawdown happens relative to the trend exit (BNB versus BTC/ETH), by strategy state.
2. Faster exit triggers (ADX alone, break below the weekly VWAP) against the buy lock.
3. Whether DDR should stay an auto-reject.

    python -m grid_bot.tools.pyramid_precheck --name pyramid-calibration [--workers 4] [--limit 0]
Every variant run here is listed in the output so a revised PLAN can declare it.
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
from grid_bot.tools import pyramid_diagnose as D
from grid_bot.tools import pyramid_report as R

STATE = {0: "other", 1: "S1", 2: "S2 lock", 3: "S3", 4: "EXITED", 5: "FROZEN", 6: "S0"}
TIMING = {"x0.5 calibrated": dict(x=0.5), "exit grid, lock, x0.5": dict(x=0.5, trend_exit="grid"),
          "exit all, lock, x0.3": dict(x=0.3, trend_exit="all")}
TRIGGERS = {f"{tr}/{sc}/x{x}": dict(x=x, trend_exit=sc, exit_trigger=tr)
            for tr in ("lock", "adx_fast", "vwap") for sc in ("grid", "all") for x in (0.5, 0.3)}


def dd_timing(a: dict) -> dict:
    """Where inside the max-drawdown interval the equity was lost, by strategy state and relative to the first exit."""
    eq, st = a["equity"], a["state"]
    i, j, depth = D.max_dd_interval(eq)
    t = np.arange(i + 1, j + 1)
    de = eq[t] - eq[t - 1]
    by_state = {}
    for code, name in STATE.items():
        m = st[t - 1] == code
        by_state[name] = {"bars": int(m.sum()), "equity_change": float(de[m].sum())}
    exited = np.where(st[i:j + 1] == 4)[0]
    first = i + int(exited[0]) if len(exited) else None
    out = {"depth": depth, "peak": str(a["times"][i]), "trough": str(a["times"][j]), "bars": int(j - i),
           "peak_state": STATE[int(st[i])], "by_state": by_state, "first_exit_lag_hours": None if first is None else int(first - i),
           "loss_before_first_exit": float(eq[first] - eq[i]) if first is not None else float(eq[j] - eq[i]),
           "loss_after_first_exit": float(eq[j] - eq[first]) if first is not None else 0.0}
    return out


def _job(args):
    symbol, path, label, ref, kw, windows, record = args
    df, cfg = R._cached(path), PyramidConfig(**{**D.REFS[ref], **kw})
    runs = [run_window(df, symbol, cfg, w["oos_start"], w["oos_end"], record=record) for w in windows]
    m = stitched_metrics(runs, D.CAPITAL)
    hs = stitch([hold_curve(r["close"], D.CAPITAL, cfg.x) for r in runs], [r["times"] for r in runs], D.CAPITAL)
    out = {"symbol": symbol, "label": label, "ref": ref, "metrics": m, "hold": curve_metrics(hs[0], pd.DatetimeIndex(hs[1]), D.CAPITAL),
           "max_gap": max(abs(r["metrics"]["cashflow_gap"]) for r in runs)}
    if record:
        out["timing"] = dd_timing(D.stitch_arrays(runs))
    return out


def run_all(symbols: List[str], windows: list, workers: int) -> List[Dict[str, Any]]:
    jobs = [(s, R.csv_path(s), lab, ref, kw, windows, True) for ref in D.REFS for lab, kw in TIMING.items() for s in symbols]
    jobs += [(s, R.csv_path(s), "T " + lab, ref, kw, windows, False) for ref in D.REFS for lab, kw in TRIGGERS.items() for s in symbols]
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            return list(ex.map(_job, jobs, chunksize=1))
    return [_job(j) for j in jobs]


def ddr_analysis(results_json: str, res: List[Dict[str, Any]]) -> dict:
    """DDR against equity MDD on the 72 calibrated setting-coin pairs and on the exit variants."""
    d = json.load(open(results_json))
    rows = [(m["eq_mdd"], m["ddr"], m["bal_mdd"], m["profit_factor"], m["fee_drag"]) for v in d["stitched"].values() for m in v["main"].values()]
    n = len(rows)
    fail_mdd = sum(r[0] > 0.30 for r in rows)
    fail_ddr = sum(r[1] is not None and r[1] > 3.5 for r in rows)
    only_ddr = sum((r[0] <= 0.30) and (r[1] is not None and r[1] > 3.5) and r[3] >= 1.5 and r[4] <= 0.30 for r in rows)
    defined = [(r[0], r[1]) for r in rows if r[1] is not None]
    corr = float(pd.Series([a for a, _ in defined]).rank().corr(pd.Series([b for _, b in defined]).rank())) if len(defined) > 2 else float("nan")   # Spearman via ranks
    ex = [r for r in res if r["label"].startswith("T ") and r["metrics"]["trend_exits"] > 0 or False]
    ex_pass_ddr_fail_mdd = sum(1 for r in ex if (r["metrics"]["ddr"] is None or r["metrics"]["ddr"] < 3.5) and r["metrics"]["eq_mdd"] >= 0.30)
    ex_med_ddr = float(np.median([r["metrics"]["ddr"] for r in ex if r["metrics"]["ddr"] is not None])) if ex else float("nan")
    cal_med_ddr = float(np.median([r[1] for r in defined])) if defined else float("nan")
    return {"pairs": n, "fail_mdd": fail_mdd, "fail_ddr": fail_ddr, "fail_only_ddr": only_ddr, "spearman_mdd_ddr": corr,
            "median_ddr_calibrated": cal_med_ddr, "exit_runs": len(ex), "median_ddr_exit_runs": ex_med_ddr,
            "exit_runs_pass_ddr_fail_mdd": ex_pass_ddr_fail_mdd,
            "median_bal_mdd_calibrated": float(np.median([r[2] for r in rows])),
            "median_bal_mdd_exit": float(np.median([r["metrics"]["bal_mdd"] for r in ex])) if ex else float("nan")}


def report(res, symbols, ddr) -> tuple:
    md = ["# Pyramid calibration follow-up: three pre-PLAN checks", "",
          "Calibration data, stitched OOS windows, 2 reference settings (W720_k2.5_K0.2, W168_k2.0_K0.2). Selection set: nothing here is a live estimate. "
          "Variants run: " + ", ".join(TIMING) + "; triggers " + ", ".join(TRIGGERS) + ".", "",
          "## 1. Where the max drawdown happens (loss split by strategy state inside the drawdown interval)", "",
          "| setting | variant | coin | DD | peak → trough | state at peak | hours to first exit | loss before first exit | loss after | loss by state (S1 / S2 / S3 / EXITED / FROZEN / S0) |", "|---|---|---|---|---|---|---|---|---|---|"]
    js: Dict[str, Any] = {"timing": {}, "triggers": {}, "ddr": ddr}
    for ref in D.REFS:
        for lab in TIMING:
            for s in symbols:
                r = next(x for x in res if x["ref"] == ref and x["label"] == lab and x["symbol"] == s)
                t = r["timing"]
                js["timing"][f"{ref}/{lab}/{s}"] = t
                bs = t["by_state"]
                md.append(f"| {ref} | {lab} | {s} | {t['depth']:.0%} | {t['peak'][:10]} → {t['trough'][:10]} | {t['peak_state']} | "
                          f"{'-' if t['first_exit_lag_hours'] is None else t['first_exit_lag_hours']} | {t['loss_before_first_exit']:.0f} | {t['loss_after_first_exit']:.0f} | "
                          + " / ".join(f"{bs[k]['equity_change']:.0f}" for k in ("S1", "S2 lock", "S3", "EXITED", "FROZEN", "S0")) + " |")
    md += ["", "## 2. Exit triggers (lock = ADX_4h ≥ 25 rising with −DI > +DI or D_ATR < −2.5; adx_fast = ADX_4h ≥ 20 rising with −DI > +DI; vwap = D_ATR < −1)", ""]
    for ref in D.REFS:
        md += [f"### {ref}", "", "| trigger / scope / X | " + " | ".join(f"{s} return / MDD / DDR / exits" for s in symbols) + " | coins MDD<30% | coins DDR<3.5 | mean return |", "|---|" + "---|" * (len(symbols) + 3)]
        for lab in TRIGGERS:
            rows = {x["symbol"]: x for x in res if x["ref"] == ref and x["label"] == "T " + lab}
            cells, n1, n2, rets = [], 0, 0, []
            for s in symbols:
                m = rows[s]["metrics"]
                n1 += m["eq_mdd"] < 0.30
                n2 += m["ddr"] is None or m["ddr"] < 3.5
                rets.append(m["return_pct"])
                cells.append(f"{m['return_pct']:.0f}% / {m['eq_mdd']:.0%} / {'n/a' if m['ddr'] is None else format(m['ddr'], '.1f')} / {m['trend_exits']}")
                js["triggers"][f"{ref}/{lab}/{s}"] = {k: m[k] for k in ("return_pct", "eq_mdd", "bal_mdd", "ddr", "profit_factor", "sharpe", "trend_exits", "pct_exited")}
            md.append(f"| {lab} | " + " | ".join(cells) + f" | {n1}/3 | {n2}/3 | {sum(rets) / len(rets):.0f}% |")
        md.append("")
    md += ["## 3. Should DDR stay an auto-reject?", "",
           f"- Calibrated runs ({ddr['pairs']} setting-coin pairs): {ddr['fail_mdd']} fail equity MDD > 30%, {ddr['fail_ddr']} fail DDR > 3.5, "
           f"{ddr['fail_only_ddr']} fail DDR while passing the other three rules. Spearman(equity MDD, DDR) = {ddr['spearman_mdd_ddr']:.2f}. "
           f"Median DDR {ddr['median_ddr_calibrated']:.1f}, median balance MDD {ddr['median_bal_mdd_calibrated']:.1%}.",
           f"- Exit variants ({ddr['exit_runs']} runs with at least one exit): median DDR {ddr['median_ddr_exit_runs']:.1f}, median balance MDD {ddr['median_bal_mdd_exit']:.1%}; "
           f"{ddr['exit_runs_pass_ddr_fail_mdd']} runs pass DDR < 3.5 while failing equity MDD < 30%.", ""]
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
    out = os.path.join("reports", a.name)
    ddr = ddr_analysis(os.path.join(out, "results.json"), res)
    md, js = report(res, a.symbols, ddr)
    js["max_gap"] = max(r["max_gap"] for r in res)
    open(os.path.join(out, "precheck.md"), "w").write(md)
    json.dump(js, open(os.path.join(out, "precheck.json"), "w"), indent=2, default=float)
    print(md)


if __name__ == "__main__":
    main()
