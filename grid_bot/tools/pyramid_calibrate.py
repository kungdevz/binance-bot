"""Pyramid grid R11 – calibration study: 24 settings x W +/- 15% x 3 coins, walk-forward, rubric on the stitched OOS result.

    python -m grid_bot.tools.pyramid_calibrate --name pyramid-calibration [--workers 4] [--limit 0]

Run only after reports/<name>/PLAN.md is committed. Writes results.json, results.md, summary.md next to the plan.
The stitched OOS result is a selection set (calibration), not a live estimate. Public data only.
"""
from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from typing import Any, Dict, List

import pandas as pd

from grid_bot.strategy.pyramid.config import PyramidConfig
from grid_bot.strategy.pyramid.metrics import score_settings, screening, stability_score
from grid_bot.strategy.pyramid.validation import (cost_pass, evaluate_setting, run_window, stitched_benchmark,
                                                  stitched_metrics, windows_table)
from grid_bot.tools import pyramid_report as R

W_GRID, K_GRID, KK_GRID = (80, 168, 336, 720), (1.6, 2.0, 2.5), (0.0, 0.2)
CRASH = (pd.Timestamp("2022-05-01"), pd.Timestamp("2023-01-01"))
X = 0.5
X_EXIT = 0.3                       # study 2: lower base share, VWAP-break trend exit
GAP_TOL = 0.01


def setting_grid() -> List[tuple]:
    return [(R.setting_name(w, k, kk), w, k, kk) for w in W_GRID for k in K_GRID for kk in KK_GRID]


def build_settings(mode: str = "base") -> List[tuple]:
    """[(name, main kwargs)]. base = study 1 (24); exit = study 2 (48: x 0.3, VWAP-break exit, scope grid / all)."""
    if mode == "base":
        return [(n, {"x": X, "w": w, "k": k, "k_buy": kk, "k_sell": kk}) for n, w, k, kk in setting_grid()]
    return [(f"{n}_exit-{sc}", {"x": X_EXIT, "w": w, "k": k, "k_buy": kk, "k_sell": kk, "trend_exit": sc, "exit_trigger": "vwap"})
            for n, w, k, kk in setting_grid() for sc in ("grid", "all")]


def variant_of(kw: Dict[str, Any], tag: str) -> Dict[str, Any]:
    return {**kw, "w": {"main": kw["w"], "minus": round(kw["w"] * 0.85), "plus": round(kw["w"] * 1.15)}[tag]}


def variant_kw(w: int, k: float, kk: float, tag: str) -> Dict[str, Any]:
    ww = {"main": w, "minus": round(w * 0.85), "plus": round(w * 1.15)}[tag]
    return {"x": X, "w": ww, "k": k, "k_buy": kk, "k_sell": kk}


def _job(args):
    symbol, path, name, tag, kw, windows, crash = args
    df, cfg = R._cached(path), PyramidConfig(**kw)
    chk = {"runs": 0, "max_abs_gap": 0.0, "bad_first_scored": 0, "errors": []}
    per, crash_res = [], None

    def check(r, start):
        chk["runs"] += 1
        chk["max_abs_gap"] = max(chk["max_abs_gap"], abs(r["metrics"]["cashflow_gap"]))
        chk["bad_first_scored"] += int(pd.Timestamp(r["first_scored"]) < pd.Timestamp(start))

    try:
        for w in windows:
            tr = run_window(df, symbol, cfg, w["train_start"], w["train_end"])
            oos = run_window(df, symbol, cfg, w["oos_start"], w["oos_end"])
            check(tr, w["train_start"])
            check(oos, w["oos_start"])
            per.append({"train": {"ret": tr["ret"], "days": tr["days"], "metrics": tr["metrics"]}, "oos": oos})
        if crash:
            c = run_window(df, symbol, cfg, *CRASH)
            check(c, CRASH[0])
            crash_res = {"ret": c["ret"], "eq_mdd": c["metrics"]["eq_mdd"], "final_equity": c["metrics"]["final_equity"]}
    except Exception as e:  # noqa: BLE001
        chk["errors"].append(f"{symbol} {name} {tag}: {type(e).__name__}: {e}")
    return symbol, name, tag, per, crash_res, chk


def run_study(symbols: List[str], windows: list, workers: int = 4, part: str = "calib", mode: str = "base") -> Dict[str, Any]:
    settings = build_settings(mode)
    jobs = [(s, R.csv_path(s, part), name, tag, variant_of(kw, tag), windows, tag == "main")
            for name, kw in settings for tag in ("main", "minus", "plus") for s in symbols]
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            out = list(ex.map(_job, jobs, chunksize=1))
    else:
        out = [_job(j) for j in jobs]
    chk = {"runs": 0, "max_abs_gap": 0.0, "bad_first_scored": 0, "errors": [], "jobs": len(jobs)}
    ev, stitched, crash, bench_runs = {}, {}, {}, {}
    for symbol, name, tag, per, crash_res, c in out:
        chk["runs"] += c["runs"]
        chk["max_abs_gap"] = max(chk["max_abs_gap"], c["max_abs_gap"])
        chk["bad_first_scored"] += c["bad_first_scored"]
        chk["errors"] += c["errors"]
        if not per:
            continue
        runs = [p["oos"] for p in per]
        st = stitched_metrics(runs, 1000.0)
        stitched.setdefault(name, {}).setdefault(tag, {})[symbol] = st
        if tag == "main":
            e = evaluate_setting(per, 1000.0)
            ev.setdefault(name, {})[symbol] = {k: v for k, v in e.items() if k not in ("stitched_curve", "stitched_times", "stitched")}
            crash.setdefault(name, {})[symbol] = crash_res
            bench_runs.setdefault(symbol, runs)
    n_win = len(windows)
    chk["expected_runs"] = len(jobs) * n_win * 2 + len(settings) * len(symbols)
    if mode == "exit":      # every setting must actually exit at least once, otherwise the exit is not active
        chk["settings_without_exit"] = [n for n, v in study_exits(ev, stitched).items() if v == 0]
    return {"stitched": stitched, "eval": ev, "crash": crash, "checks": chk, "bench_runs": bench_runs}


def study_exits(ev: Dict[str, Any], stitched: Dict[str, Any]) -> Dict[str, int]:
    return {n: sum(m.get("trend_exits", 0) for m in v["main"].values()) for n, v in stitched.items() if "main" in v}


def chain_without_best(rets: List[float]) -> float:
    """Total return of the chained windows after removing the single best window (selection guard)."""
    if len(rets) < 2:
        return 0.0
    r = sorted(rets)[:-1]
    out = 1.0
    for x in r:
        out *= 1 + x
    return out - 1


def decide(study: Dict[str, Any], symbols: List[str], base_stress: Dict[str, Any] | None = None, mode: str = "base",
           x: float = X) -> Dict[str, Any]:
    """Rubric on the stitched OOS result, pass rule, go / no-go. Stress must be supplied for the winner (or None if no winner)."""
    main = {n: v["main"] for n, v in study["stitched"].items() if "main" in v and len(v["main"]) == len(symbols)}
    stab = {}
    for n in main:
        tags = study["stitched"][n]
        if all(t in tags and len(tags[t]) == len(symbols) for t in ("minus", "plus")):
            stab[n] = sum(stability_score(main[n][s]["sharpe"], tags["minus"][s]["sharpe"], tags["plus"][s]["sharpe"])
                          for s in symbols) / len(symbols)
    scored = score_settings(main, stab, use_ddr=(mode == "base"))
    hold = {s: stitched_benchmark(study["bench_runs"][s], 1000.0, x) for s in symbols}
    bh = {s: stitched_benchmark(study["bench_runs"][s], 1000.0, 1.0) for s in symbols}
    out = {"scored": scored, "stability": stab, "hold_x": hold, "buy_hold": bh, "winner": scored["winner"], "pass_rule": None,
           "cost_stress": None, "go": False, "reasons": []}
    w = scored["winner"]
    if w is None:
        out["reasons"].append("every setting was auto-rejected: no winner")
        return out
    n = len(symbols)
    mdd_b = {s: bool(main[w][s]["eq_mdd"] < hold[s]["eq_mdd"]) for s in symbols}
    ret_b = {s: bool(main[w][s]["return_pct"] > hold[s]["return_pct"]) for s in symbols}
    if mode == "base":
        beats = {s: mdd_b[s] and ret_b[s] for s in symbols}
        out["pass_rule"] = {"per_coin": beats, "passed": sum(beats.values()) >= 2}
        if not out["pass_rule"]["passed"]:
            out["reasons"].append(f"winner {w} beats hold X on stitched OOS return and equity MDD for {sum(beats.values())} of {n} coins (needs 2)")
    else:
        guard = {s: bool(chain_without_best([x["oos_ret"] for x in study["eval"][w][s]["windows"]]) > 0) for s in symbols}
        ok = sum(mdd_b.values()) >= 2 and sum(ret_b.values()) >= 2 and sum(guard.values()) >= 2
        out["pass_rule"] = {"per_coin": {s: mdd_b[s] and ret_b[s] for s in symbols}, "mdd_beats": mdd_b, "return_beats": ret_b,
                            "guard_positive_without_best_window": guard, "passed": ok}
        if sum(mdd_b.values()) < 2:
            out["reasons"].append(f"winner {w} beats hold X (x {x}) on equity MDD for {sum(mdd_b.values())} of {n} coins (needs 2)")
        if sum(ret_b.values()) < 2:
            out["reasons"].append(f"winner {w} beats hold X (x {x}) on stitched OOS return for {sum(ret_b.values())} of {n} coins (needs 2)")
        if sum(guard.values()) < 2:
            out["reasons"].append(f"winner {w}: return stays positive without its best window on {sum(guard.values())} of {n} coins (needs 2)")
    if base_stress is not None:
        cp = {s: cost_pass(base_stress["cost_1.5x"][s]) for s in symbols}
        out["cost_stress"] = {"per_coin": cp, "passed": sum(cp.values()) >= 2}
        if not out["cost_stress"]["passed"]:
            out["reasons"].append(f"winner {w} passes the 1.5x cost test on {sum(cp.values())} of {len(symbols)} coins (needs 2)")
    out["go"] = bool(out["pass_rule"]["passed"] and out["cost_stress"] and out["cost_stress"]["passed"])
    return out


def checks_ok(chk: Dict[str, Any]) -> bool:
    return not chk["errors"] and not chk.get("settings_without_exit") and chk["max_abs_gap"] <= GAP_TOL and chk["bad_first_scored"] == 0 and chk["runs"] == chk["expected_runs"]


def report(name: str, study: Dict[str, Any], dec: Dict[str, Any], windows: list, symbols: List[str], stress: Dict[str, Any] | None,
           screen: Dict[str, Any], mode: str = "base", x: float = X) -> str:
    chk, sc = study["checks"], dec["scored"]
    L = [f"# {name}: calibration study", "",
         "**All out-of-sample numbers below are a selection set (calibration): choosing the best of %d on them" % len(study["stitched"]) + " is biased upward. "
         "They are not an estimate of live performance. Only the untouched hold-out (R12) is unbiased.**", "",
         f"Windows: {len(windows)} (6-month train, 7-day embargo, 2-month OOS). Settings: {len(study['stitched'])} x 3 coins, each also at W x 0.85 and W x 1.15."
         + (f" Mode exit: X {x}, VWAP-break trend exit (D_ATR < -1), scope grid / all; DDR reported, not an auto-reject." if mode == "exit" else ""), "",
         "## Decision", ""]
    L.append(f"**{'GO' if dec['go'] else 'NO-GO'}: the hold-out {'may be run' if dec['go'] else 'is NOT run; it stays unused for a revised design'}.**")
    L += [f"- {r}" for r in dec["reasons"]]
    L += ["", f"Winner by rubric: {dec['winner'] or 'none'} (max {sc['max_points']} points).", ""]
    L += ["## Run checks", "", f"- runs {chk['runs']} (expected {chk['expected_runs']}), errors {len(chk['errors'])}, max |cashflow_gap| {chk['max_abs_gap']:.4f} USDT, "
          f"warm-up bars scored: {chk['bad_first_scored']} -> {'PASS' if checks_ok(chk) else 'FAIL'}"]
    L += [f"- error: {e}" for e in chk["errors"][:5]]
    L += ["", "## Rubric (stitched OOS, mean over coins)", "", "| setting | status | safety | cash flow | efficiency | stability | total | mean OOS return | mean eqMDD | weekly cash flow USDT | % time all USDT | exits |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    main = {n: v["main"] for n, v in study["stitched"].items()}
    rows = []
    for n, per in main.items():
        ret = sum(m["return_pct"] for m in per.values()) / len(per)
        mdd = sum(m["eq_mdd"] for m in per.values()) / len(per)
        wk = 1000.0 * sum(m["weekly_yield"] for m in per.values()) / len(per)
        ex = sum(m["pct_exited"] for m in per.values()) / len(per)
        nx = sum(m.get("trend_exits", 0) for m in per.values())
        tail = f" {wk:.2f} | {ex:.0%} | {nx} |"
        if n in sc["scores"]:
            v = sc["scores"][n]
            rows.append((v["total"], f"| {n} | kept | {v['safety']:.1f} | {v['cashflow']:.1f} | {v['efficiency']:.1f} | {v['stability']:.1f} | {v['total']:.1f} | {ret:.1f}% | {mdd:.1%} |" + tail))
        else:
            rows.append((-1, f"| {n} | rejected | - | - | - | - | - | {ret:.1f}% | {mdd:.1%} |" + tail))
    L += [r for _, r in sorted(rows, key=lambda x: -x[0])]
    L += ["", f"Auto-rejected settings: {len(sc['rejected'])} of {len(main)}. Reasons (first coin shown per setting):", ""]
    for n, why in list(sc["rejected"].items())[:30]:
        L.append(f"- {n}: {why[0]}" + (f" (+{len(why) - 1} more)" if len(why) > 1 else ""))
    L += ["", "## Benchmarks on the same OOS windows (1,000 USDT per window, chained)", "", f"| coin | hold X (x {x}) return | hold X eqMDD | buy&hold return | buy&hold eqMDD |", "|---|---|---|---|---|"]
    for s in symbols:
        h, b = dec["hold_x"][s], dec["buy_hold"][s]
        L.append(f"| {s} | {h['return_pct']:.1f}% | {h['eq_mdd']:.1%} | {b['return_pct']:.1f}% | {b['eq_mdd']:.1%} |")
    L += ["", "Current engine: not rerun on these windows (it needs the local DynamoDB stack and perp data). Reference only: `docs/BACKTEST_RESULTS.md` "
          "reports no current-engine variant profitable on average, losing 19-37% over 2021-12 to 2026-12.", ""]
    if dec["winner"]:
        w = dec["winner"]
        L += [f"## Winner {w}: pass rule (" + ("beats hold X on stitched OOS return and equity MDD on at least 2 of 3 coins each, and stays positive without its best window on 2 of 3" if mode == "exit" else "beats hold X on stitched OOS return and on equity MDD, at least 2 of 3 coins") + ")", "",
              "| coin | OOS return | hold X return | OOS eqMDD | hold X eqMDD | beats |", "|---|---|---|---|---|---|"]
        for s in symbols:
            m, h = main[w][s], dec["hold_x"][s]
            L.append(f"| {s} | {m['return_pct']:.1f}% | {h['return_pct']:.1f}% | {m['eq_mdd']:.1%} | {h['eq_mdd']:.1%} | {'yes' if dec['pass_rule']['per_coin'][s] else 'no'} |")
        e = study["eval"][w]
        L += ["", "| coin | mean window | worst window | % windows > 0 | WFE |", "|---|---|---|---|---|"]
        for s in symbols:
            o = e[s]["oos_stats"]
            wfe = "n/a" if e[s]["wfe"] is None else "%.0f%%" % e[s]["wfe"]
            L.append(f"| {s} | {o['mean']:.1%} | {o['worst']:.1%} | {o['share_positive']:.0%} | {wfe} |")
        if stress:
            L += ["", "Stress on the full calibration period (W x 0.85 / x 1.15, 1.5x costs, adverse path):", "", R.stress_markdown(w, stress)]
    L += ["", "## Crash set 2022-05 to 2022-12 (survival test, not used for ranking)", "", "| setting | " + " | ".join(f"{s} return / eqMDD" for s in symbols) + " |", "|---|" + "---|" * len(symbols)]
    for n, per in study["crash"].items():
        L.append(f"| {n} | " + " | ".join(f"{per[s]['ret']:.1%} / {per[s]['eq_mdd']:.1%}" if per.get(s) else "n/a" for s in symbols) + " |")
    L += ["", "## Asset screening (manual Category 1)", "", "| coin | annual vol | listing age (y) | mean 24h quote volume |", "|---|---|---|---|"]
    for s, a in screen.items():
        L.append(f"| {s} | {a['annual_vol']:.0%}{'' if a['vol_ok'] else ' (<20%)'} | {a['listing_age_years']:.1f}{'' if a['age_ok'] else ' (<3)'} | {a['mean_24h_quote_volume']:.3g} |")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["base", "exit"], default="base")
    ap.add_argument("--name", default=None)
    ap.add_argument("--symbols", nargs="+", default=["BTCUSDT", "ETHUSDT", "BNBUSDT"])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0, help="use only the first N windows (smoke test)")
    a = ap.parse_args()
    name = a.name or ("pyramid-calibration" if a.mode == "base" else "pyramid-calibration-2")
    x = X if a.mode == "base" else X_EXIT
    out = os.path.join("reports", name)
    if not os.path.exists(os.path.join(out, "PLAN.md")):
        raise SystemExit(f"{out}/PLAN.md must exist and be committed before the study runs")
    windows = R.data_windows(a.symbols)
    windows = windows[:a.limit] if a.limit else windows
    study = run_study(a.symbols, windows, a.workers, mode=a.mode)
    dec = decide(study, a.symbols, mode=a.mode, x=x)
    stress = None
    if dec["winner"]:
        kw = dict(build_settings(a.mode))[dec["winner"]]
        stress = R.stress(a.symbols, kw)
        dec = decide(study, a.symbols, stress, mode=a.mode, x=x)
    screen = {s: screening(R._cached(R.csv_path(s)), s, R.CALIB_START) for s in a.symbols}
    md = report(name, study, dec, windows, a.symbols, stress, screen, a.mode, x)
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "summary.md"), "w").write(windows_table(windows) + "\n" + md)
    pub = {"label": "selection set (calibration), not a live estimate", "mode": a.mode, "decision": {k: v for k, v in dec.items()},
           "stitched": study["stitched"], "eval": study["eval"], "crash": study["crash"], "checks": study["checks"],
           "stress": stress, "screening": screen}
    json.dump(pub, open(os.path.join(out, "results.json"), "w"), indent=2, default=float)
    print(md[:6000])


if __name__ == "__main__":
    main()
