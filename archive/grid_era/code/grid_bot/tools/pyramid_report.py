"""Pyramid grid R9 – report tool: one run or a sweep over (W, k, K) settings and coins.

    python -m grid_bot.tools.pyramid_report run   --symbol ETHUSDT --name pyr_eth
    python -m grid_bot.tools.pyramid_report sweep --symbols BTCUSDT ETHUSDT BNBUSDT --w 168 336 --k 1.6 2.0 --kk 0 0.2 --name pyr_sweep [--stability]
    python -m grid_bot.tools.pyramid_report walkforward --name pyr_wf --w 168 --k 2.0 --kk 0.2 [--dry-run] [--limit 4]
    python -m grid_bot.tools.pyramid_report stress --name pyr_stress --w 168 --k 2.0 --kk 0.2
    python -m grid_bot.tools.pyramid_report hash --w 168 --k 2.0 --kk 0.2
    python -m grid_bot.tools.pyramid_report holdout --name pyr_final --plan reports/pyr_final/PLAN.md --w 168 --k 2.0 --kk 0.2 [--force --reason "..."]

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
from grid_bot.strategy.pyramid.validation import (adaptive, cost_pass, evaluate_setting, make_windows, run_window,
                                                  stress_configs, windows_table)
from grid_bot.tools import pyramid_guard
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


# ---- walk-forward (R10) --------------------------------------------------------------------------------
_DF: Dict[str, pd.DataFrame] = {}


def _cached(path: str) -> pd.DataFrame:
    if path not in _DF:
        _DF[path] = load(path)
    return _DF[path]


def _wf_job(args):
    symbol, path, name, kw, windows = args
    df, cfg = _cached(path), PyramidConfig(**kw)
    out = [{"train": run_window(df, symbol, cfg, w["train_start"], w["train_end"]),
            "oos": run_window(df, symbol, cfg, w["oos_start"], w["oos_end"])} for w in windows]
    return symbol, name, out


def data_windows(symbols: List[str], part: str = "calib", first_start=None, **kw) -> list:
    end = min(_cached(csv_path(s, part))["Time"].max() for s in symbols) + pd.Timedelta(hours=1)
    return make_windows(CALIB_START, end, first_start=first_start, **kw)


def walkforward(symbols: List[str], settings: List[tuple], windows: list, part: str = "calib", workers: int = 4,
                capital: float = 1000.0) -> Dict[str, Any]:
    """settings: [(name, PyramidConfig kwargs)]. Fixed-setting evaluation on every window plus the adaptive variant."""
    jobs = [(s, csv_path(s, part), n, kw, windows) for n, kw in settings for s in symbols]
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            out = list(ex.map(_wf_job, jobs))
    else:
        out = [_wf_job(j) for j in jobs]
    res: Dict[str, Dict[str, Any]] = {}
    train_metrics: Dict[int, Dict[str, Dict[str, Any]]] = {}
    oos_rets: Dict[str, Dict[str, List[float]]] = {}
    for symbol, name, per_window in out:
        res.setdefault(name, {})[symbol] = evaluate_setting(per_window, capital)
        oos_rets.setdefault(name, {})[symbol] = [w["oos"]["ret"] for w in per_window]
        for i, w in enumerate(per_window):
            train_metrics.setdefault(i, {}).setdefault(name, {})[symbol] = w["train"]["metrics"]
    oos_days = [(w["oos_end"] - w["oos_start"]).days for w in windows]
    return {"settings": res, "adaptive": adaptive(train_metrics, oos_rets, oos_days), "windows": windows}


def walkforward_markdown(name: str, wf: Dict[str, Any]) -> str:
    L = [f"# {name}: walk-forward ({len(wf['windows'])} windows, 6-month train, 7-day embargo, 2-month OOS)", "",
         "**The stitched OOS result is a selection set (calibration): picking the best setting on it is biased upward. "
         "It is not an estimate of live performance. The unbiased test is the R12 hold-out.**", "",
         "| setting | coin | stitched OOS return | CAGR | eqMDD | Sharpe | mean window | worst window | % windows > 0 | WFE |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for n, per in wf["settings"].items():
        for s, e in per.items():
            st, o = e["stitched"], e["oos_stats"]
            w = "n/a" if e["wfe"] is None else f"{e['wfe']:.0f}%"
            L.append(f"| {n} | {s} | {st['return_pct']:.1f}% | {st['cagr']:.1%} | {st['eq_mdd']:.1%} | {st['sharpe']:.2f} | "
                     f"{o['mean']:.1%} | {o['worst']:.1%} | {o['share_positive']:.0%} | {w} |")
    ad = wf["adaptive"]
    L += ["", f"## Adaptive variant (best rubric setting on each train window; {ad['cash_windows']} of {len(ad['picks'])} windows had no winner and stayed in cash)", "",
          "| coin | total return | annualized |", "|---|---|---|"]
    for c, v in ad["coins"].items():
        L.append(f"| {c} | {v['total_return']:.1%} | {v['annualized']:.1%} |")
    L.append("\nReported only; the winner is chosen by the fixed-setting rubric (R11).\n")
    return "\n".join(L) + "\n"


def write_walkforward(name: str, wf: Dict[str, Any]) -> str:
    out = os.path.join("reports", name)
    os.makedirs(out, exist_ok=True)
    pub = {"settings": {n: {s: {k: v for k, v in e.items() if k not in ("stitched_curve", "stitched_times")} for s, e in per.items()}
                        for n, per in wf["settings"].items()},
           "adaptive": wf["adaptive"], "windows": [{k: str(v) if k != "i" else v for k, v in w.items()} for w in wf["windows"]],
           "label": "selection set (calibration), not a live estimate"}
    json.dump(pub, open(os.path.join(out, "walkforward.json"), "w"), indent=2, default=float)
    md = walkforward_markdown(name, wf)
    open(os.path.join(out, "walkforward.md"), "w").write(windows_table(wf["windows"]) + "\n" + md)
    return md


# ---- stress (R10) -------------------------------------------------------------------------------------
def stress(symbols: List[str], base: Dict[str, Any], part: str = "calib") -> Dict[str, Any]:
    out = {}
    for tag, kw in stress_configs(base, base.get("w", 168)).items():
        out[tag] = {s: run_one(s, csv_path(s, part), PyramidConfig(**kw)) for s in symbols}
    out["pass_1.5x"] = {s: cost_pass(out["cost_1.5x"][s]) for s in symbols}
    return out


def stress_markdown(name: str, st: Dict[str, Any]) -> str:
    L = [f"# {name}: stress tests", "", "| variant | coin | final | CAGR | eqMDD | PF | fee drag | wk yield | Sharpe |", "|---|---|---|---|---|---|---|---|---|"]
    for tag in ("base", "w_minus", "w_plus", "cost_1.5x", "adverse"):
        for s, m in st[tag].items():
            L.append(f"| {tag} | {s} | {m['final_equity']:.0f} | {m['cagr']:.1%} | {m['eq_mdd']:.1%} | {m['profit_factor']:.2f} | "
                     f"{m['fee_drag']:.1%} | {m['weekly_yield']:.3%} | {m['sharpe']:.2f} |")
    L += ["", "Manual §8.3 pass test at 1.5x costs (profit factor > 1.5 and positive mean weekly net cash flow): "
          + ", ".join(f"{s}: {'PASS' if v else 'FAIL'}" for s, v in st["pass_1.5x"].items()), ""]
    return "\n".join(L) + "\n"


# ---- hold-out (R10 guard, used by R12) ------------------------------------------------------------------
def run_holdout(plan: str, kw: Dict[str, Any], symbols: List[str], name: str, force: bool = False, reason: str = "",
                runner=None) -> str:
    """Run the untouched hold-out once. Raises HoldoutRefused unless PLAN.md is committed with this config hash."""
    cfg = PyramidConfig(**kw)
    info = pyramid_guard.guard(plan, cfg.hash(), force, reason)
    runner = runner or (lambda s: run_one(s, csv_path(s, "holdout"), cfg))
    res = {s: runner(s) for s in symbols}
    out = os.path.join("reports", name)
    os.makedirs(out, exist_ok=True)
    json.dump({"guard": info, "config_hash": cfg.hash(), "results": res}, open(os.path.join(out, "holdout.json"), "w"), indent=2, default=float)
    L = [f"# {name}: hold-out result", "", f"Config hash {cfg.hash()}, plan commit {info['commit']}, run at {info['time']}."]
    if info["forced"]:
        L.append(f"**FORCED RERUN. Reason: {info['reason']}**")
    L += ["", "| coin | final | CAGR | eqMDD | PF | fee drag | wk yield | Sharpe | gap |", "|---|---|---|---|---|---|---|---|---|"]
    for s, m in res.items():
        L.append(f"| {s} | {m['final_equity']:.0f} | {m['cagr']:.1%} | {m['eq_mdd']:.1%} | {m['profit_factor']:.2f} | "
                 f"{m['fee_drag']:.1%} | {m['weekly_yield']:.3%} | {m['sharpe']:.2f} | {m['cashflow_gap']:.2f} |")
    md = "\n".join(L) + "\n"
    open(os.path.join(out, "holdout.md"), "w").write(md)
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
    for cmd in ("walkforward", "stress", "hash", "holdout"):
        p = sub.add_parser(cmd)
        p.add_argument("--name", default="pyr_" + cmd)
        p.add_argument("--symbols", nargs="+", default=["BTCUSDT", "ETHUSDT", "BNBUSDT"])
        p.add_argument("--x", type=float, default=0.5)
        for flag, default, typ in (("--w", [168], int), ("--k", [2.0], float), ("--kk", [0.2], float)):
            p.add_argument(flag, type=typ, nargs="+" if cmd == "walkforward" else None, default=default if cmd == "walkforward" else default[0])
    wfp = sub.choices["walkforward"]
    wfp.add_argument("--workers", type=int, default=4)
    wfp.add_argument("--dry-run", action="store_true", help="print the window table and exit")
    wfp.add_argument("--limit", type=int, default=0, help="use only the first N windows")
    hp = sub.choices["holdout"]
    hp.add_argument("--plan", required=True)
    hp.add_argument("--force", action="store_true")
    hp.add_argument("--reason", default="")
    a = ap.parse_args()
    if a.cmd in ("hash", "stress", "holdout"):
        kw = {"x": a.x, "w": a.w, "k": a.k, "k_buy": a.kk, "k_sell": a.kk}
        if a.cmd == "hash":
            return print(PyramidConfig(**kw).hash())
        if a.cmd == "stress":
            st = stress(a.symbols, kw)
            md = stress_markdown(a.name, st)
            os.makedirs(os.path.join("reports", a.name), exist_ok=True)
            open(os.path.join("reports", a.name, "stress.md"), "w").write(md)
            json.dump(st, open(os.path.join("reports", a.name, "stress.json"), "w"), indent=2, default=float)
            return print(md)
        try:
            return print(run_holdout(a.plan, kw, a.symbols, a.name, a.force, a.reason))
        except pyramid_guard.HoldoutRefused as e:
            raise SystemExit(f"HOLD-OUT REFUSED: {e}")
    if a.cmd == "walkforward":
        wins = data_windows(a.symbols)
        wins = wins[:a.limit] if a.limit else wins
        if a.dry_run:
            return print(windows_table(wins))
        settings = [(setting_name(w, k, kk), {"x": a.x, "w": w, "k": k, "k_buy": kk, "k_sell": kk}) for w in a.w for k in a.k for kk in a.kk]
        return print(write_walkforward(a.name, walkforward(a.symbols, settings, wins, workers=a.workers)))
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
