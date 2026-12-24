"""Pyramid grid R9 – report tool: one run or a sweep over (W, k, K) settings and coins.

    python -m grid_bot.tools.pyramid_report run   --symbol ETHUSDT --name pyr_eth
    python -m grid_bot.tools.pyramid_report sweep --symbols BTCUSDT ETHUSDT BNBUSDT --w 168 336 --k 1.6 2.0 --kk 0 0.2 --name pyr_sweep [--stability]

Writes reports/<name>/results.json, results.md, summary.md. Every result stores its config hash. Public data only.
"""
from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from typing import Any, Dict, List

import pandas as pd

from grid_bot.strategy.pyramid.config import PyramidConfig
from grid_bot.strategy.pyramid.metrics import (benchmarks, compute_metrics, current_engine_benchmark, score_settings,
                                               screening, stability_score)
from grid_bot.strategy.pyramid.session import run_backtest
from grid_bot.tools.pyramid_data import CALIB_START, WARMUP_DAYS

DATA_DIR = "data"


def csv_path(symbol: str, part: str = "calib") -> str:
    return os.path.join(DATA_DIR, f"{symbol}_1h_pyr_{part}.csv")


def load(path: str) -> pd.DataFrame:
    return pd.read_csv(path, parse_dates=["Time"])


def setting_name(w: int, k: float, kk: float) -> str:
    return f"W{w}_k{k}_K{kk}"


def scoring_start(df: pd.DataFrame, path: str) -> pd.Timestamp:
    """Calibration is scored from CALIB_START; a hold-out file is scored after its 100 warm-up days."""
    return CALIB_START if "calib" in os.path.basename(path) else df["Time"].min() + pd.Timedelta(days=WARMUP_DAYS)


def run_one(symbol: str, path: str, cfg: PyramidConfig) -> Dict[str, Any]:
    df = load(path)
    r = run_backtest(df, cfg, symbol, start_time=scoring_start(df, path))
    m = compute_metrics(r, cfg.capital)
    m["symbol"], m["dataset"], m["start_time"] = symbol, os.path.basename(path), str(df["Time"].iloc[r["start"]])
    return m


def _job(args):
    symbol, path, kw = args
    return symbol, kw, run_one(symbol, path, PyramidConfig(**kw))


def sweep(symbols: List[str], ws: List[int], ks: List[float], kks: List[float], part: str = "calib",
          workers: int = 4, stability: bool = False, base: Dict[str, Any] | None = None) -> Dict[str, Any]:
    base = base or {}
    jobs, keys = [], []
    for w in ws:
        for k in ks:
            for kk in kks:
                variants = [("main", w)]
                if stability:
                    variants += [("minus", round(w * 0.85)), ("plus", round(w * 1.15))]
                for tag, ww in variants:
                    for s in symbols:
                        kw = {**base, "w": ww, "k": k, "k_buy": kk, "k_sell": kk}
                        jobs.append((s, csv_path(s, part), kw))
                        keys.append((setting_name(w, k, kk), tag, s))
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            out = list(ex.map(_job, jobs))
    else:
        out = [_job(j) for j in jobs]
    results: Dict[str, Dict[str, Any]] = {}
    side: Dict[str, Dict[str, Dict[str, float]]] = {}
    for (name, tag, s), (_, _, m) in zip(keys, out):
        if tag == "main":
            results.setdefault(name, {})[s] = m
        else:
            side.setdefault(name, {}).setdefault(s, {})[tag] = m["sharpe"]
    stab = None
    if stability:
        stab = {n: sum(stability_score(results[n][s]["sharpe"], v["minus"], v["plus"]) for s, v in side[n].items()) / len(side[n])
                for n in results}
    return {"results": results, "stability": stab}


def bench_and_screen(symbols: List[str], part: str, x: float, current_engine: bool = False) -> Dict[str, Any]:
    out = {}
    for s in symbols:
        df = load(csv_path(s, part))
        m = run_one(s, csv_path(s, part), PyramidConfig(x=x))          # same start bar as the strategy runs
        start = df.index[df["Time"] == pd.Timestamp(m["start_time"])][0]
        b = benchmarks(df["Close"].to_numpy(float)[start:], df["Time"].iloc[start:], 1000.0, x)
        out[s] = {"benchmarks": b, "screening": screening(df, s, df["Time"].iloc[0]), "start_time": m["start_time"]}
        if current_engine:
            out[s]["current_engine"] = current_engine_benchmark(csv_path(s, part).replace("_pyr_calib", "_1h_1857d"))
    return out


def _f(v, d=2):
    return "n/a" if v is None else (f"{v:.{d}f}" if isinstance(v, (int, float)) else str(v))


def results_markdown(results: Dict[str, Dict[str, Any]]) -> str:
    lines = ["| setting | coin | final | CAGR | eqMDD | DDR | PF | fee drag | wk yield | % pos wk | Sharpe | Sortino | Calmar | frozen | gap |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, per in results.items():
        for s, m in per.items():
            lines.append(f"| {name} | {s} | {m['final_equity']:.0f} | {m['cagr']:.1%} | {m['eq_mdd']:.1%} | {m['ddr_text']} | "
                         f"{m['profit_factor']:.2f} | {m['fee_drag']:.1%} | {m['weekly_yield']:.3%} | {m['pct_pos_weeks']:.0%} | "
                         f"{m['sharpe']:.2f} | {m['sortino']:.2f} | {m['calmar']:.2f} | {m['pct_frozen']:.0%} | {m['cashflow_gap']:.2f} |")
    return "\n".join(lines) + "\n"


def summary_markdown(name: str, results, scored, extra) -> str:
    L = [f"# {name}: Pyramid grid summary", "",
         f"Settings: {len(results)}. Max points {scored['max_points']}" + ("" if scored["max_points"] == 100 else " (stability not run)") + ".", ""]
    if scored["winner"] is None:
        L += ["**No winner: every setting was auto-rejected.**", ""]
    else:
        L += [f"**Best setting: {scored['winner']}**", "", "| setting | safety | cash flow | efficiency | stability | total |", "|---|---|---|---|---|---|"]
        for k, v in sorted(scored["scores"].items(), key=lambda kv: -kv[1]["total"]):
            L.append(f"| {k} | {v['safety']:.1f} | {v['cashflow']:.1f} | {v['efficiency']:.1f} | {v['stability']:.1f} | {v['total']:.1f} |")
        L.append("")
    if scored["rejected"]:
        L += ["## Auto-rejected", ""]
        for k, why in scored["rejected"].items():
            L.append(f"- {k}: " + "; ".join(why))
        L.append("")
    if extra:
        L += ["## Benchmarks and screening (same start bar, 1,000 USDT)", "", "| coin | hold X return | hold X eqMDD | buy&hold return | buy&hold eqMDD | vol | age (y) | 24h quote vol |", "|---|---|---|---|---|---|---|---|"]
        for s, e in extra.items():
            h, b, sc = e["benchmarks"]["hold_x"], e["benchmarks"]["buy_hold"], e["screening"]
            L.append(f"| {s} | {h['return_pct']:.1f}% | {h['eq_mdd']:.1%} | {b['return_pct']:.1f}% | {b['eq_mdd']:.1%} | "
                     f"{sc['annual_vol']:.0%}{'' if sc['vol_ok'] else ' (<20%)'} | {sc['listing_age_years']:.1f}{'' if sc['age_ok'] else ' (<3)'} | {sc['mean_24h_quote_volume']:.3g} |")
        L.append("")
    return "\n".join(L) + "\n"


def write_report(name: str, sw: Dict[str, Any], extra: Dict[str, Any] | None) -> str:
    out = os.path.join("reports", name)
    os.makedirs(out, exist_ok=True)
    scored = score_settings(sw["results"], sw["stability"])
    json.dump({"results": sw["results"], "stability": sw["stability"], "scored": scored, "extra": extra},
              open(os.path.join(out, "results.json"), "w"), indent=2, default=float)
    open(os.path.join(out, "results.md"), "w").write(results_markdown(sw["results"]))
    md = summary_markdown(name, sw["results"], scored, extra)
    open(os.path.join(out, "summary.md"), "w").write(md)
    return md


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd in ("run", "sweep"):
        p = sub.add_parser(cmd)
        p.add_argument("--name", required=True)
        p.add_argument("--part", default="calib", choices=["calib", "holdout"])
        p.add_argument("--x", type=float, default=0.5)
        p.add_argument("--workers", type=int, default=4)
        p.add_argument("--current-engine", action="store_true", help="also run the current engine (needs its data and local DynamoDB)")
    sub.choices["run"].add_argument("--symbol", default="ETHUSDT")
    for flag, default, typ in (("--w", [168], int), ("--k", [2.0], float), ("--kk", [0.2], float)):
        sub.choices["run"].add_argument(flag, type=typ, default=default[0])
        sub.choices["sweep"].add_argument(flag, type=typ, nargs="+", default=default)
    sw = sub.choices["sweep"]
    sw.add_argument("--symbols", nargs="+", default=["BTCUSDT", "ETHUSDT", "BNBUSDT"])
    sw.add_argument("--stability", action="store_true", help="also run W x 0.85 and W x 1.15 for the stability score")
    a = ap.parse_args()
    if a.cmd == "run":
        res = sweep([a.symbol], [a.w], [a.k], [a.kk], a.part, 1, False, {"x": a.x})
        symbols = [a.symbol]
    else:
        res = sweep(a.symbols, a.w, a.k, a.kk, a.part, a.workers, a.stability, {"x": a.x})
        symbols = a.symbols
    md = write_report(a.name, res, bench_and_screen(symbols, a.part, a.x, a.current_engine))
    print(md)


if __name__ == "__main__":
    main()
