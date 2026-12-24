"""Study 3 read-only diagnostics (no tuning): Tier-1 reject breakdown, BTC walk-forward spot vs hedge decomposition, 1.5x cost.

Re-runs exactly the configurations of `reports/pyramid-calibration-3/` (same code, data and windows) to expose numbers the study
did not store. Nothing here selects or changes a parameter.

    python -m grid_bot.tools.pyramid_study3_diag --name pyramid-calibration-3 [--workers 4]
"""
from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from grid_bot.strategy.pyramid.config import PyramidConfig
from grid_bot.strategy.pyramid.metrics import REJECT, compute_metrics, curve_metrics, hold_curve
from grid_bot.strategy.pyramid.session import run_backtest
from grid_bot.strategy.pyramid.validation import WARMUP_DAYS, make_windows, stitched_metrics
from grid_bot.tools import pyramid_study3 as S

GATES = ("eq_mdd", "ddr", "pf", "fee_drag")


def gates_failed(m: dict) -> list:
    out = []
    if m["eq_mdd"] > REJECT["eq_mdd"]:
        out.append("eq_mdd")
    if m["ddr"] is not None and m["ddr"] > REJECT["ddr"]:
        out.append("ddr")
    if m["profit_factor"] < REJECT["pf"]:
        out.append("pf")
    if m["fee_drag"] > REJECT["fee_drag"]:
        out.append("fee_drag")
    return out


def _is_job(a):
    symbol, name, kw, start, end = a
    r = S._run(symbol, kw, start, end)
    m = r["metrics"]
    return symbol, name, {k: m[k] for k in ("eq_mdd", "ddr", "bal_mdd", "profit_factor", "fee_drag", "return_pct", "sells")}


def run_full(symbol: str, kw: dict, start, end) -> dict:
    """Same slice and scoring as validation.run_window, but keeps the session for the spot / hedge split."""
    df, perp, fund = S.market(symbol)
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    t = df["Time"]
    sl = df[(t >= start - pd.Timedelta(days=WARMUP_DAYS)) & (t < end)].reset_index(drop=True)
    cfg = PyramidConfig(**kw)
    r = run_backtest(sl, cfg, symbol, start_time=start, perp=perp, funding=fund)
    i0, s = r["start"], r["session"]
    eq = r["equity"][i0:]
    h = s.hedge
    spot_sales = [x for e in [s.main] for x in e.sales]
    return {"ret": float(eq[-1] / cfg.capital - 1), "days": (len(eq) - 1) / 24.0, "metrics": compute_metrics(r, cfg.capital), "curve": eq,
            "times": sl["Time"].to_numpy()[i0:], "sales": [(t - i0, x) for t, x in s.sales_log if t >= i0],
            "fees": s.fees_total() + (h.fees if h else 0.0), "slippage": s.slippage_total(), "adx": np.asarray(r["adx"])[i0:],
            "close": sl["Close"].to_numpy(float)[i0:],
            "spot_sales": spot_sales, "wallet": s.main.wallet, "spot_fees": s.fees_total(), "spot_slip": s.slippage_total(),
            "hedge_trades": list(h.trades), "hedge_reasons": list(h.trade_reasons), "hedge_pnl": h.realized, "hedge_funding": h.funding,
            "hedge_fees": h.fees, "hedge_open_end": h.unrealized(), "hedge_liq": h.liquidations, "gap": r["cashflow_gap"]}


def _wf_job(a):
    symbol, i, kw, start, end = a
    return symbol, i, run_full(symbol, kw, start, end)


def pf(xs):
    pos, neg = sum(x for x in xs if x > 0), -sum(x for x in xs if x < 0)
    return (99.0 if pos > 0 else 0.0) if neg == 0 else pos / neg


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--name", default="pyramid-calibration-3")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    out = os.path.join("reports", a.name)
    res = json.load(open(os.path.join(out, "results.json")))
    symbols = list(res["tier2"])
    sets = S.settings()
    kw_of = dict(sets)
    sp = {k: (pd.Timestamp(x), pd.Timestamp(y)) for k, (x, y) in res["splits"].items()}
    L = ["# Study 3 read-only diagnostics", "", "Re-runs of the study-3 configurations (same code, data, windows); no parameter was selected or changed. "
         "Selection set, not a live estimate.", ""]
    js = {}
    # 1. Tier-1 in-sample reject breakdown
    jobs = [(s, n, kw, *sp["is"]) for s in symbols for n, kw in sets]
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        is_res = list(ex.map(_is_job, jobs, chunksize=4))
    L += ["## 1. Tier-1 in-sample (2021-11-22 → 2024-12-09): why all 216 settings were rejected", "",
          "| coin | settings | fail eqMDD > 30% | fail DDR > 3.5 | fail PF < 1.5 | fail fee drag > 30% | fail only eqMDD | fail only DDR | fail only PF | best eqMDD | median eqMDD / DDR / PF | hold X 0.425 eqMDD |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    js["tier1"] = {}
    for s in symbols:
        rows = [m for x, n, m in is_res if x == s]
        f = [gates_failed(m) for m in rows]
        cnt = Counter(g for x in f for g in x)
        only = Counter(x[0] for x in f if len(x) == 1)
        df = S.market(s)[0]
        c = df[(df["Time"] >= sp["is"][0]) & (df["Time"] < sp["is"][1])]["Close"].to_numpy(float)
        hx = curve_metrics(hold_curve(c, 1000.0 * 0.85, 0.5) + 150.0, pd.DatetimeIndex(df[(df["Time"] >= sp["is"][0]) & (df["Time"] < sp["is"][1])]["Time"]), 1000.0)
        ddrs = [m["ddr"] for m in rows if m["ddr"] is not None]
        primary = max(GATES, key=lambda g: cnt[g])
        js["tier1"][s] = {"counts": dict(cnt), "only": dict(only), "primary": primary, "n": len(rows),
                          "best_eq_mdd": min(m["eq_mdd"] for m in rows), "hold_eq_mdd": hx["eq_mdd"]}
        L.append(f"| {s} | {len(rows)} | {cnt['eq_mdd']} | {cnt['ddr']} | {cnt['pf']} | {cnt['fee_drag']} | {only['eq_mdd']} | {only['ddr']} | {only['pf']} | "
                 f"{min(m['eq_mdd'] for m in rows):.1%} | {np.median([m['eq_mdd'] for m in rows]):.1%} / {np.median(ddrs) if ddrs else float('nan'):.1f} / "
                 f"{np.median([m['profit_factor'] for m in rows]):.2f} | {hx['eq_mdd']:.1%} |")
    L += ["", "Primary blocker (most failures): " + ", ".join(f"{s} {js['tier1'][s]['primary']}" for s in symbols) +
          ". Hold X here = 50% of the 85% spot capital in coin at the first close, the rest and the 15% reserve in USDT.", ""]
    # 2. BTC walk-forward decomposition and 1.5x cost
    s = "BTCUSDT"
    wins = make_windows(*sp["wf"])
    picks = res["tier2"][s]["picks"]
    jobs, jobs15 = [], []
    for w, p in zip(wins, picks):
        if p:
            jobs.append((s, w["i"], kw_of[p], w["oos_start"], w["oos_end"]))
            jobs15.append((s, w["i"], {**kw_of[p], "cost_mult": 1.5}, w["oos_start"], w["oos_end"]))
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        base = {i: r for _, i, r in ex.map(_wf_job, jobs, chunksize=1)}
        hi = {i: r for _, i, r in ex.map(_wf_job, jobs15, chunksize=1)}
    flat = lambda w: S.flat_run(S.market(s)[0], w["oos_start"], w["oos_end"])  # noqa: E731
    seq = [base[w["i"]] if p else flat(w) for w, p in zip(wins, picks)]
    seq15 = [hi[w["i"]] if p else flat(w) for w, p in zip(wins, picks)]
    st, st15 = stitched_metrics(seq, 1000.0), stitched_metrics(seq15, 1000.0)
    level, scaled = 1000.0, {"spot": [], "hedge": [], "wallet": 0.0, "spot_fees": 0.0, "hedge_pnl": 0.0, "funding": 0.0, "hedge_fees": 0.0, "reasons": Counter(), "by_reason": {}}
    for r in seq:
        k = level / 1000.0
        if not r.get("flat"):
            scaled["spot"] += [x * k for x in r["spot_sales"]]
            scaled["hedge"] += [x * k for x in r["hedge_trades"]]
            scaled["wallet"] += r["wallet"] * k
            scaled["spot_fees"] += r["spot_fees"] * k
            scaled["hedge_pnl"] += r["hedge_pnl"] * k
            scaled["funding"] += r["hedge_funding"] * k
            scaled["hedge_fees"] += r["hedge_fees"] * k
            for x, why in zip(r["hedge_trades"], r["hedge_reasons"]):
                scaled["reasons"][why] += 1
                scaled["by_reason"].setdefault(why, []).append(x * k)
        level *= 1 + r["ret"]
    sp_pf, hd_pf, all_pf = pf(scaled["spot"]), pf(scaled["hedge"]), pf(scaled["spot"] + scaled["hedge"])
    L += ["## 2. BTC walk-forward OOS: spot grid vs perp hedge", "",
          f"Stitched check: final equity {st['final_equity']:.0f} (study {res['tier2'][s]['stitched']['final_equity']:.0f}), PF {st['profit_factor']:.2f} "
          f"(study {res['tier2'][s]['stitched']['profit_factor']:.2f}). Trade values are scaled by the chained window level, as in the stitched metrics.", "",
          "| part | trades | gross profit | gross loss | net | PF |", "|---|---|---|---|---|---|"]
    for lab, xs in (("spot grid sales (lots and base)", scaled["spot"]), ("perp hedge (PnL + funding − fees)", scaled["hedge"]), ("all", scaled["spot"] + scaled["hedge"])):
        L.append(f"| {lab} | {len(xs)} | {sum(x for x in xs if x > 0):.1f} | {-sum(x for x in xs if x < 0):.1f} | {sum(xs):.1f} | {pf(xs):.2f} |")
    L += ["", "| hedge close reason | count | net | wins |", "|---|---|---|---|"]
    for why, xs in sorted(scaled["by_reason"].items()):
        L.append(f"| {why} | {len(xs)} | {sum(xs):.1f} | {sum(x > 0 for x in xs)} |")
    L += ["", f"Cash-Flow Wallet (positive spot realized swept): {scaled['wallet']:.1f} USDT; spot fees {scaled['spot_fees']:.1f}. Hedge: PnL {scaled['hedge_pnl']:.1f}, "
          f"funding {scaled['funding']:+.1f}, futures fees {scaled['hedge_fees']:.1f}.", "",
          "### 1.5× fees and slippage on the same picks (informational; spot and futures fees and slippage × 1.5)", "",
          "| run | return | eqMDD | PF | weekly yield | §8.3 pass (PF > 1.5 and weekly yield > 0) |", "|---|---|---|---|---|---|"]
    for lab, m in (("1×", st), ("1.5×", st15)):
        L.append(f"| {lab} | {m['return_pct']:.1f}% | {m['eq_mdd']:.1%} | {m['profit_factor']:.2f} | {m['weekly_yield']:.3%} | {'PASS' if m['profit_factor'] > 1.5 and m['weekly_yield'] > 0 else 'FAIL'} |")
    gaps = max(abs(r["gap"]) for r in base.values()) if base else 0.0
    L += ["", f"Run checks: {len(is_res)} in-sample runs, {len(base)} + {len(hi)} OOS runs, max |cashflow_gap| {gaps:.2e}.", ""]
    js["btc"] = {"stitched_pf": st["profit_factor"], "spot_pf": sp_pf, "hedge_pf": hd_pf, "all_pf": all_pf, "spot_n": len(scaled["spot"]),
                 "hedge_n": len(scaled["hedge"]), "reasons": dict(scaled["reasons"]), "wallet": scaled["wallet"],
                 "hedge_pnl": scaled["hedge_pnl"], "funding": scaled["funding"], "hedge_fees": scaled["hedge_fees"],
                 "cost15": {k: st15[k] for k in ("return_pct", "eq_mdd", "profit_factor", "weekly_yield")}}
    md = "\n".join(L) + "\n"
    open(os.path.join(out, "diagnostics.md"), "w").write(md)
    json.dump(js, open(os.path.join(out, "diagnostics.json"), "w"), indent=2, default=float)
    print(md)


if __name__ == "__main__":
    main()
