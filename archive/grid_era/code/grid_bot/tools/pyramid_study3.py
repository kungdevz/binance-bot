"""Pyramid grid – calibration study 3, aligned with the manual (§8.1–8.3) and `docs/CEX_Grid_Mathematical_Specification_EN.md`.

Data: calibration files 2021-11-22 -> end, split 60 / 20 / 20 by time (7-day embargo between parts, fresh capital, 100-day warm-up).
  Tier 1: 60% in-sample calibrates (k, c, K, ADX lock) per coin and per W; 20% validation picks W per coin; the final 20% is the
          untouched single-shot hold-out (not run here).
  Tier 2: walk-forward on the first 80% (6-month train -> 7-day embargo -> 2-month OOS, step 2 months). On each train window and coin
          the best rubric setting of the 216 is picked; if none passes the auto-rejects or its train return <= 0 the next OOS window
          stays flat in USDT. The stitched OOS result gives the hard gates (WFE, stability, auto-rejects, regime coverage).
Strategy: X 0.5, 15% margin reserve, STATE 4 below D = perp short hedge only (50% of coin held, 2x isolated), wallet never touched.
Only spot /USDT pairs and their USDⓈ-M perps. Public data only.

    python -m grid_bot.tools.pyramid_study3 --name pyramid-calibration-3 [--workers 4] [--limit 0] [--dry-run]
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
from grid_bot.strategy.pyramid.indicators import compute_indicators
from grid_bot.strategy.pyramid.metrics import curve_metrics, hold_curve, score_settings, screening
from grid_bot.strategy.pyramid.validation import annualize, cost_pass, make_windows, run_window, stitch, stitched_metrics
from grid_bot.tools import pyramid_report as R
from grid_bot.tools.pyramid_data import CALIB_START

W_GRID, K_GRID, KK_GRID = (80, 168, 336, 720), (1.6, 2.0, 2.5), (0.0, 0.2)
C_GRID, LOCK_GRID = (0.5, 0.65, 0.8), (22.0, 25.0, 28.0)
EMBARGO = pd.Timedelta(days=7)
CAPITAL = 1000.0
GATES = dict(wfe=50.0, stability=0.15, sideways=0.40, bull=0.20, bear=0.20)
BASE = dict(x=0.5, below_d="hedge", hedge_share=0.5, hedge_leverage=2.0, margin_reserve=0.15)


# ---- configuration --------------------------------------------------------------------------------------
def settings() -> List[tuple]:
    out = []
    for w in W_GRID:
        for k in K_GRID:
            for kk in KK_GRID:
                for c in C_GRID:
                    for lock in LOCK_GRID:
                        name = f"W{w}_k{k}_K{kk}_c{c}_adx{int(lock)}"
                        out.append((name, {**BASE, "w": w, "k": k, "k_buy": kk, "k_sell": kk, "c_atr": c,
                                           "adx_lock": lock, "adx_unlock": lock - 3.0}))
    return out


def shift_w(kw: Dict[str, Any], tag: str) -> Dict[str, Any]:
    return {**kw, "w": {"main": kw["w"], "minus": round(kw["w"] * 0.85), "plus": round(kw["w"] * 1.15)}[tag]}


def splits(end) -> Dict[str, tuple]:
    """60 / 20 / 20 by time of the scored calibration span; 7-day embargo before validation and before the hold-out."""
    s, e = CALIB_START, pd.Timestamp(end)
    span = e - s
    a, b = (s + span * 0.6).normalize(), (s + span * 0.8).normalize()
    return {"is": (s, a), "val": (a + EMBARGO, b), "holdout": (b + EMBARGO, e), "wf": (s, b)}


# ---- data cache (per worker) ------------------------------------------------------------------------------
_P: Dict[str, Any] = {}


def market(symbol: str):
    if symbol not in _P:
        d = R.DATA_DIR
        perp = pd.read_csv(os.path.join(d, f"{symbol}_PERP_1h_1857d.csv"), parse_dates=["Time"])
        fund = pd.read_csv(os.path.join(d, f"{symbol}_FUNDING_1857d.csv"))
        _P[symbol] = (R._cached(R.csv_path(symbol)), perp, fund)
    return _P[symbol]


def _run(symbol: str, kw: Dict[str, Any], start, end, full: bool = False) -> Dict[str, Any]:
    df, perp, fund = market(symbol)
    r = run_window(df, symbol, PyramidConfig(**kw), start, end, perp=perp, funding=fund)
    out = {"ret": r["ret"], "days": r["days"], "metrics": r["metrics"], "first_scored": str(r["first_scored"])}
    if full:
        out.update({k: r[k] for k in ("curve", "times", "sales", "fees", "slippage", "adx", "close")})
    return out


def _job(a):
    kind, symbol, name, kw, start, end, full = a
    return kind, symbol, name, str(start), _run(symbol, kw, start, end, full)


def pmap(jobs: list, workers: int) -> list:
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            return list(ex.map(_job, jobs, chunksize=4))
    return [_job(j) for j in jobs]


# ---- pure helpers (tested) ----------------------------------------------------------------------------------
def pick(per_setting: Dict[str, Dict[str, Any]], symbol: str) -> tuple:
    """Best rubric setting for one coin; returns (name, scored) or (None, scored) when all are rejected."""
    scored = score_settings({n: {symbol: m} for n, m in per_setting.items()}, use_ddr=True)
    return scored["winner"], scored


def flat_run(df: pd.DataFrame, start, end) -> Dict[str, Any]:
    """Stand aside in USDT for a window: flat equity, no trades."""
    t = df["Time"]
    tm = df.loc[(t >= pd.Timestamp(start)) & (t < pd.Timestamp(end)), "Time"].to_numpy()
    n = len(tm)
    m = {"cashflow_gap": 0.0, "lock_activations": 0, "pct_time_s1": 0.0, "upper_resets": 0, "lower_resets": 0, "returns": 0,
         "pct_frozen": 0.0, "pct_hedged": 0.0, "trend_exits": 0, "pct_exited": 0.0, "s0_timeouts": 0, "config_hash": "flat"}
    return {"ret": 0.0, "days": (n - 1) / 24.0, "metrics": m, "curve": np.full(n, CAPITAL), "times": tm, "sales": [], "fees": 0.0,
            "slippage": 0.0, "adx": np.full(n, np.nan), "close": np.full(n, np.nan), "flat": True}


def wfe_stitched(train_rets: List[float], train_days: List[float], oos_ret: float, oos_days: float):
    """WFE (%) = annualized stitched OOS return / annualized stitched IS return x 100; None when the IS figure is <= 0."""
    is_total = float(np.prod([1 + r for r in train_rets]) - 1) if train_rets else 0.0
    is_ann, oos_ann = annualize(is_total, sum(train_days)), annualize(oos_ret, oos_days)
    return (None if is_ann <= 0 else oos_ann / is_ann * 100.0), is_ann, oos_ann


def stability(sh: float, sh_minus: float, sh_plus: float) -> Dict[str, Any]:
    """|Sharpe(W +/- 15%) - Sharpe(W)| / |Sharpe(W)| <= 0.15 on both sides (hard gate)."""
    if sh == 0:
        return {"minus": None, "plus": None, "passed": False}
    dm, dp = abs(sh_minus - sh) / abs(sh), abs(sh_plus - sh) / abs(sh)
    return {"minus": dm, "plus": dp, "passed": bool(dm <= GATES["stability"] and dp <= GATES["stability"])}


def regime_weeks(ind: pd.DataFrame, close: pd.Series, mask) -> Dict[str, float]:
    """Share of OOS weeks: sideways (mean ADX_4h < 25), bull / bear (ADX >= 25 and mean +DI > / <= -DI)."""
    x = pd.DataFrame({"adx": ind["adx"], "dir": ind["plus_di"] - ind["minus_di"], "c": close}).loc[mask].dropna()
    wk = x.index.normalize() - pd.to_timedelta(x.index.normalize().weekday, unit="D")
    g = x.groupby(wk)
    w = pd.DataFrame({"adx": g["adx"].mean(), "dir": g["dir"].mean(), "n": g.size()})
    w = w[w["n"] >= 24]
    n = max(len(w), 1)
    side = w["adx"] < 25
    out = {"weeks": len(w), "sideways": float(side.sum() / n), "bull": float(((~side) & (w["dir"] > 0)).sum() / n),
           "bear": float(((~side) & (w["dir"] <= 0)).sum() / n)}
    out["passed"] = bool(out["sideways"] >= GATES["sideways"] and out["bull"] >= GATES["bull"] and out["bear"] >= GATES["bear"])
    return out


def auto_reject(m: Dict[str, Any], symbol: str) -> List[str]:
    from grid_bot.strategy.pyramid.metrics import reject_reasons
    return reject_reasons({symbol: m}, use_ddr=True)


def coin_gates(t1: Dict[str, Any], t2: Dict[str, Any], symbol: str) -> Dict[str, Any]:
    g = {"tier1_config": t1.get("final") is not None,
         "oos_auto_rejects": [] if t2.get("stitched") is None else auto_reject(t2["stitched"], symbol),
         "wfe": t2.get("wfe"), "wfe_ok": t2.get("wfe") is not None and t2["wfe"] >= GATES["wfe"],
         "stability_ok": bool(t2.get("stability", {}).get("passed")), "regime_ok": bool(t2.get("regime", {}).get("passed")),
         "cost_1.5x_ok": bool(t1.get("stress_pass"))}
    g["oos_ok"] = t2.get("stitched") is not None and not g["oos_auto_rejects"]
    g["go"] = all([g["tier1_config"], g["oos_ok"], g["wfe_ok"], g["stability_ok"], g["regime_ok"], g["cost_1.5x_ok"]])
    return g


# ---- the study ----------------------------------------------------------------------------------------------
def run_study(symbols: List[str], workers: int = 4, limit: int = 0) -> Dict[str, Any]:
    end = min(market(s)[0]["Time"].max() for s in symbols) + pd.Timedelta(hours=1)
    sp = splits(end)
    wins = make_windows(*sp["wf"])
    wins = wins[:limit] if limit else wins
    sets = settings()
    kw_of = dict(sets)
    chk = {"runs": 0, "max_abs_gap": 0.0, "bad_first_scored": 0, "errors": []}

    def note(kind, start, r):
        chk["runs"] += 1
        chk["max_abs_gap"] = max(chk["max_abs_gap"], abs(r["metrics"]["cashflow_gap"]))
        chk["bad_first_scored"] += int(pd.Timestamp(r["first_scored"]) < pd.Timestamp(start))

    # stage 1: all 216 settings on the Tier-1 in-sample part and on every train window
    jobs = [("is", s, n, kw, *sp["is"], False) for s in symbols for n, kw in sets]
    jobs += [("train", s, n, kw, w["train_start"], w["train_end"], False) for s in symbols for n, kw in sets for w in wins]
    res1 = pmap(jobs, workers)
    is_m: Dict[str, Dict[str, Any]] = {s: {} for s in symbols}
    tr_m: Dict[tuple, Dict[str, Any]] = {}
    for kind, s, n, start, r in res1:
        note(kind, start, r)
        if kind == "is":
            is_m[s][n] = r
        else:
            tr_m.setdefault((s, start), {})[n] = r
    # Tier 1: per coin and W, best (k, c, K, ADX) on IS; then the validation part picks W
    t1: Dict[str, Any] = {}
    jobs = []
    for s in symbols:
        best_w = {}
        for w in W_GRID:
            cand = {n: is_m[s][n]["metrics"] for n in is_m[s] if kw_of[n]["w"] == w}
            win, _ = pick(cand, s)
            best_w[w] = win
            if win:
                jobs.append(("val", s, win, kw_of[win], *sp["val"], False))
        t1[s] = {"is_best_per_w": best_w}
    # Tier 2: per window and coin, best train setting -> OOS (and W +/- 15%), or flat
    t2_plan: Dict[str, List[Dict[str, Any]]] = {s: [] for s in symbols}
    for s in symbols:
        for w in wins:
            m = tr_m[(s, str(w["train_start"]))]
            win, _ = pick({n: r["metrics"] for n, r in m.items()}, s)
            ok = win is not None and m[win]["ret"] > 0
            t2_plan[s].append({"window": w, "pick": win if ok else None, "train_ret": m[win]["ret"] if win else None,
                               "train_days": m[win]["days"] if win else m[next(iter(m))]["days"]})
            if ok:
                for tag in ("main", "minus", "plus"):
                    jobs.append((f"oos-{tag}-{w['i']}", s, win, shift_w(kw_of[win], tag), w["oos_start"], w["oos_end"], True))
    res2 = pmap(jobs, workers)
    oos: Dict[tuple, Dict[str, Any]] = {}
    for kind, s, n, start, r in res2:
        note(kind, start, r)
        if kind == "val":
            t1[s].setdefault("val", {})[n] = r
        else:
            oos[(s, kind)] = r
    # Tier 1 final per coin + 1.5x cost stress on the validation part
    jobs = []
    for s in symbols:
        val = t1[s].get("val", {})
        win, _ = pick({n: r["metrics"] for n, r in val.items()}, s) if val else (None, None)
        t1[s]["final"] = win
        if win:
            t1[s]["final_config"] = kw_of[win]
            t1[s]["final_hash"] = PyramidConfig(**kw_of[win]).hash()
            jobs.append(("stress", s, win, {**kw_of[win], "cost_mult": 1.5}, *sp["val"], False))
    for kind, s, n, start, r in pmap(jobs, workers):
        note(kind, start, r)
        t1[s]["stress"] = r["metrics"]
        t1[s]["stress_pass"] = cost_pass(r["metrics"])
    # Tier 2 stitching and gates
    t2: Dict[str, Any] = {}
    for s in symbols:
        df = market(s)[0]
        ind = compute_indicators(df)
        close = df.set_index("Time")["Close"]
        mask = np.zeros(len(ind), bool)
        runs = {"main": [], "minus": [], "plus": []}
        tr_r, tr_d, picks = [], [], []
        for p in t2_plan[s]:
            w = p["window"]
            mask |= (ind.index >= w["oos_start"]) & (ind.index < w["oos_end"])
            if p["train_ret"] is not None:
                tr_r.append(p["train_ret"])
                tr_d.append(p["train_days"])
            picks.append(p["pick"])
            for tag in runs:
                runs[tag].append(oos[(s, f"oos-{tag}-{w['i']}")] if p["pick"] else flat_run(df, w["oos_start"], w["oos_end"]))
        st = {tag: stitched_metrics(v, CAPITAL) for tag, v in runs.items()}
        oos_days = sum(r["days"] for r in runs["main"])
        wfe, is_ann, oos_ann = wfe_stitched(tr_r, tr_d, st["main"]["return_pct"] / 100, oos_days)
        hold_parts = [r for r in runs["main"]]
        hc = stitch([hold_curve(market(s)[0].set_index("Time").loc[pd.DatetimeIndex(r["times"]), "Close"].to_numpy(), CAPITAL, BASE["x"])
                     for r in hold_parts], [r["times"] for r in hold_parts], CAPITAL)
        t2[s] = {"picks": picks, "flat_windows": sum(p is None for p in picks), "stitched": st["main"],
                 "stitched_minus": st["minus"], "stitched_plus": st["plus"], "wfe": wfe, "is_ann": is_ann, "oos_ann": oos_ann,
                 "stability": stability(st["main"]["sharpe"], st["minus"]["sharpe"], st["plus"]["sharpe"]),
                 "regime": regime_weeks(ind, close, mask),
                 "hold_x": curve_metrics(hc[0], pd.DatetimeIndex(hc[1]), CAPITAL),
                 "window_returns": [r["ret"] for r in runs["main"]],
                 "window_wallet": [r["metrics"].get("wallet_end", 0.0) for r in runs["main"]]}
    gates = {s: coin_gates(t1[s], t2[s], s) for s in symbols}
    chk["expected_runs"] = len(symbols) * len(sets) * (1 + len(wins)) + sum(1 for x in res2) + sum(1 for s in symbols if t1[s].get("final"))
    return {"splits": {k: [str(a), str(b)] for k, (a, b) in sp.items()}, "windows": len(wins), "settings": len(sets),
            "tier1": t1, "tier2": t2, "gates": gates, "checks": chk,
            "go_coins": [s for s in symbols if gates[s]["go"]]}


def checks_ok(chk: Dict[str, Any]) -> bool:
    return not chk["errors"] and chk["max_abs_gap"] <= 0.01 and chk["bad_first_scored"] == 0 and chk["runs"] == chk["expected_runs"]


def report(name: str, st: Dict[str, Any], symbols: List[str]) -> str:
    sp, g, t1, t2, chk = st["splits"], st["gates"], st["tier1"], st["tier2"], st["checks"]
    L = [f"# {name}: calibration study 3 (manual-aligned)", "",
         "Selection set: Tier-1 validation and the stitched walk-forward OOS are calibration results, not live estimates. "
         "Only the single-shot hold-out (final 20%) is unbiased; it is not run by this tool.", "",
         f"Splits: in-sample {sp['is'][0][:10]} → {sp['is'][1][:10]}, validation {sp['val'][0][:10]} → {sp['val'][1][:10]}, "
         f"hold-out {sp['holdout'][0][:10]} → {sp['holdout'][1][:10]}. Walk-forward on {sp['wf'][0][:10]} → {sp['wf'][1][:10]}: {st['windows']} windows. "
         f"Settings: {st['settings']} per coin (W × k × K × c × ADX lock).", "",
         "## Decision per coin", "",
         "| coin | GO | Tier-1 config | OOS auto-rejects | WFE ≥ 50% | stability ±15% | regime 40/20/20 | 1.5× cost |", "|---|---|---|---|---|---|---|---|"]
    for s in symbols:
        x = g[s]
        wfe = "n/a" if x["wfe"] is None else f"{x['wfe']:.0f}%"
        L.append(f"| {s} | {'**GO**' if x['go'] else 'NO-GO'} | {t1[s].get('final') or 'none'} | {'; '.join(x['oos_auto_rejects']) or 'pass'} | "
                 f"{wfe} {'pass' if x['wfe_ok'] else 'FAIL'} | {'pass' if x['stability_ok'] else 'FAIL'} | {'pass' if x['regime_ok'] else 'FAIL'} | {'pass' if x['cost_1.5x_ok'] else 'FAIL'} |")
    L += ["", f"Hold-out: {'run once for ' + ', '.join(st['go_coins']) + ' with the Tier-1 config hash(es)' if st['go_coins'] else 'NOT run (no coin passed every gate)'}.", "",
          "## Run checks", "", f"runs {chk['runs']} (expected {chk['expected_runs']}), errors {len(chk['errors'])}, max |cashflow_gap| {chk['max_abs_gap']:.2e} USDT, "
          f"warm-up bars scored {chk['bad_first_scored']} → {'PASS' if checks_ok(chk) else 'FAIL'}", "",
          "## Walk-forward (stitched OOS of the per-window picks)", "",
          "| coin | return | CAGR | eqMDD | DDR | PF | fee drag | wk yield | % pos wk | Sharpe (W / −15% / +15%) | flat windows | hold X return / eqMDD |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in symbols:
        x = t2[s]
        m = x["stitched"]
        L.append(f"| {s} | {m['return_pct']:.1f}% | {m['cagr']:.1%} | {m['eq_mdd']:.1%} | {m['ddr_text']} | {m['profit_factor']:.2f} | {m['fee_drag']:.0%} | "
                 f"{m['weekly_yield']:.3%} | {m['pct_pos_weeks']:.0%} | {m['sharpe']:.2f} / {x['stitched_minus']['sharpe']:.2f} / {x['stitched_plus']['sharpe']:.2f} | "
                 f"{x['flat_windows']}/{len(x['picks'])} | {x['hold_x']['return_pct']:.1f}% / {x['hold_x']['eq_mdd']:.1%} |")
    L += ["", "| coin | regime weeks (sideways / bull / bear) | WFE | IS ann. / OOS ann. |", "|---|---|---|---|"]
    for s in symbols:
        r, x = t2[s]["regime"], t2[s]
        L.append(f"| {s} | {r['sideways']:.0%} / {r['bull']:.0%} / {r['bear']:.0%} ({r['weeks']} wk) | {'n/a' if x['wfe'] is None else format(x['wfe'], '.0f') + '%'} | {x['is_ann']:.1%} / {x['oos_ann']:.1%} |")
    L += ["", "## Tier 1 (60% in-sample → 20% validation)", "", "| coin | best per W on IS | final (validation) | validation return / eqMDD / PF | 1.5× cost PF / wk yield |", "|---|---|---|---|---|"]
    for s in symbols:
        x = t1[s]
        v = x.get("val", {}).get(x.get("final"), {}).get("metrics") if x.get("final") else None
        sm = x.get("stress")
        L.append(f"| {s} | {', '.join(f'W{w}: {n or "none"}' for w, n in x['is_best_per_w'].items())} | {x.get('final') or 'none'} | "
                 + (f"{v['return_pct']:.1f}% / {v['eq_mdd']:.1%} / {v['profit_factor']:.2f}" if v else "-") + " | "
                 + (f"{sm['profit_factor']:.2f} / {sm['weekly_yield']:.3%}" if sm else "-") + " |")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--name", default="pyramid-calibration-3")
    ap.add_argument("--symbols", nargs="+", default=["BTCUSDT", "ETHUSDT", "BNBUSDT"])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true", help="print splits, windows and run count, then exit")
    a = ap.parse_args()
    out = os.path.join("reports", a.name)
    if a.dry_run:
        end = min(market(s)[0]["Time"].max() for s in a.symbols) + pd.Timedelta(hours=1)
        sp = splits(end)
        wins = make_windows(*sp["wf"])
        print({k: (str(x), str(y)) for k, (x, y) in sp.items()}, "windows", len(wins), "settings", len(settings()),
              "stage-1 runs", len(a.symbols) * len(settings()) * (1 + len(wins)))
        return
    if not os.path.exists(os.path.join(out, "PLAN.md")):
        raise SystemExit(f"{out}/PLAN.md must exist and be committed before the study runs")
    st = run_study(a.symbols, a.workers, a.limit)
    md = report(a.name, st, a.symbols)
    open(os.path.join(out, "summary.md"), "w").write(md)
    screen = {s: screening(market(s)[0], s, CALIB_START) for s in a.symbols}
    json.dump({**st, "screening": screen}, open(os.path.join(out, "results.json"), "w"), indent=2, default=float)
    print(md[:6000])


if __name__ == "__main__":
    main()
