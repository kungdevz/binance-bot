"""Hold-out vs in-sample, per the frozen plan in reports/holdout-2022-2024/PLAN.md."""
import json, statistics as st
from grid_bot.tools.backtest_report import variant_name

LABELS = ["down", "drift", "sideways", "up"]
CANDS = ["liquidate", "liquidate+gate:buy+tp2", "carry_all+tp2", "carry_all+gate:buy+tp2"]


def load(results, tiles):
    lab = {t["dataset"]: t["label"] for t in json.load(open(tiles))}
    by = {}
    for r in json.load(open(results)):
        by.setdefault(variant_name(r["params"]), {})[r["dataset"]] = r
    return by, lab


def stats(by, lab, v):
    rs = by[v]
    ret = [r["return_pct"] for r in rs.values()]
    base = by["liquidate"]
    d = [rs[k]["return_pct"] - base[k]["return_pct"] for k in rs if k in base]
    pos, neg = sum(x for x in ret if x > 0), -sum(x for x in ret if x < 0)
    return {
        "n": len(ret), "mean": st.mean(ret), "median": st.median(ret), "worst": min(ret), "best": max(ret),
        "prof": sum(x > 0 for x in ret), "sd": st.pstdev(ret),
        "pf": pos / neg if neg else float("inf"),
        "dmean": st.mean(d), "dbetter": sum(x > 0.005 for x in d), "dn": len(d),
        "lab": {l: st.mean([rs[k]["return_pct"] for k in rs if lab[k] == l]) for l in LABELS if any(lab[k] == l for k in rs)},
        "tp": st.mean(r["grid_tp_pnl"] for r in rs.values()), "forced": st.mean(r["forced_exit_pnl"] for r in rs.values()),
        "buys": st.mean(r["grid_buys"] for r in rs.values()), "dd": st.mean(r["max_drawdown_pct"] for r in rs.values()),
    }


H, hl = load("reports/holdout-2022-2024/results.json", "data/tiles_holdout/tiles.json")
I, il = load("reports/hedge-tp2-fixed/results.json", "data/tiles_of/tiles.json")

runs = sum(len(v) for v in H.values())
errs = sum(r["errors"] for v in H.values() for r in v.values())
gap = max(abs(r["cashflow_gap"]) for v in H.values() for r in v.values())
naked = sum(r["hedge_naked_bars"] for v in H.values() for r in v.values())
print(f"checks: runs {runs} (expected {4 * len(hl)}), errors {errs}, max |cashflow_gap| {gap}, naked-hedge bars {naked}")
print(f"labels hold-out: { {l: sum(1 for x in hl.values() if x == l) for l in LABELS} }  in-sample: { {l: sum(1 for x in il.values() if x == l) for l in LABELS} }")
print()
print(f"{'variant':26s} {'set':8s} {'mean':>7s} {'median':>7s} {'worst':>7s} {'prof':>8s} {'PF':>5s} {'mean/sd':>7s} | " + " ".join(f"{l:>8s}" for l in LABELS) + f" | {'Δ vs default':>13s} {'better':>8s} | verdict")
for v in CANDS:
    for name, by, lab in (("in", I, il), ("holdout", H, hl)):
        s = stats(by, lab, v)
        verdict = ""
        if v != "liquidate" and name == "holdout":
            ok = s["dmean"] > 0 and s["dbetter"] > s["dn"] / 2
            verdict = "HOLDS" if ok else "does not hold"
        dcol = "" if v == "liquidate" else f"{s['dmean']:+6.2f} pp   {s['dbetter']:3d}/{s['dn']:<3d}"
        print(f"{v:26s} {name:8s} {s['mean']:+7.2f} {s['median']:+7.2f} {s['worst']:+7.2f} {s['prof']:3d}/{s['n']:<4d} {s['pf']:5.2f} {s['mean'] / s['sd'] if s['sd'] else 0:+7.2f} | "
              + " ".join(f"{s['lab'].get(l, float('nan')):+8.2f}" for l in LABELS) + f" | {dcol:>22s} | {verdict}")
    print()
print("PnL parts per block (USDT), hold-out: grid TP / forced exits / buys / mean max DD")
for v in CANDS:
    s = stats(H, hl, v)
    print(f"  {v:26s} TP {s['tp']:+6.1f}  forced {s['forced']:+7.1f}  buys {s['buys']:5.1f}  DD {s['dd']:+5.2f}%")
print()
print("Worst 5 hold-out blocks for the default:")
base = H["liquidate"]
for k in sorted(base, key=lambda k: base[k]["return_pct"])[:5]:
    r = base[k]
    print(f"  {k:22s} {hl[k]:8s} price {r['price_change_pct']:+6.1f}%  " + "  ".join(f"{v.split('+')[0][:4]}{'+' + '+'.join(v.split('+')[1:]) if '+' in v else ''} {H[v][k]['return_pct']:+6.2f}" for v in CANDS))
