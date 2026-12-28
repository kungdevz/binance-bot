"""Pyramid v1 spot-only ablation (no perp hedge): Study 3 walk-forward / calibration machinery with `hedge_enabled=False`.

Variants (reports/pyramid-v1-no-hedge/PLAN.md): S3 (hedged control, = Study 3), A (85% spot, X 0.5), B (100% spot, X 0.5), C (85% spot, X 0.3).

    python -m grid_bot.tools.pyramid_nohedge run --variant A [--workers 4] [--limit 0]
    python -m grid_bot.tools.pyramid_nohedge summary
"""
from __future__ import annotations

import argparse
import json
import os
from typing import Any, Dict, List

from grid_bot.tools import pyramid_study3 as S

OUT = os.path.join("reports", "pyramid-v1-no-hedge")
SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT"]
BASE_S3 = dict(S.BASE)
VARIANTS: Dict[str, Dict[str, Any]] = {
    "S3": dict(BASE_S3),
    "A": {**BASE_S3, "hedge_enabled": False},
    "B": {**BASE_S3, "hedge_enabled": False, "margin_reserve": 0.0},
    "C": {**BASE_S3, "hedge_enabled": False, "x": 0.3},
}
LABEL = {"S3": "Study 3 (hedged)", "A": "A: 85% spot, X 0.5", "B": "B: 100% spot, X 0.5", "C": "C: 85% spot, X 0.3"}
HARVESTER = "Harvester v2.1 (informational): yield 2.9-3.5%, MDD 9.1-17.9%"


def run_variant(name: str, workers: int, limit: int) -> None:
    S.BASE.clear()
    S.BASE.update(VARIANTS[name])
    if not os.path.exists(os.path.join(OUT, "PLAN.md")):
        raise SystemExit(f"{OUT}/PLAN.md must exist and be committed before any run")
    st = run_study(workers, limit)
    d = os.path.join(OUT, name)
    os.makedirs(d, exist_ok=True)
    md = S.report(f"pyramid-v1-no-hedge variant {name}", st, SYMBOLS)
    open(os.path.join(d, "summary.md"), "w").write(md)
    json.dump({**st, "variant": name, "base": VARIANTS[name]}, open(os.path.join(d, "results.json"), "w"), indent=2, default=float)
    print(md)
    print("checks_ok", S.checks_ok(st["checks"]))


def run_study(workers: int, limit: int) -> Dict[str, Any]:
    return S.run_study(SYMBOLS, workers, limit)


def wallet_total(window_wallet: List[float], window_returns: List[float], capital: float = S.CAPITAL) -> float:
    """USDT swept to the Cash-Flow Wallet over the stitched OOS, each window scaled by the compounding level."""
    level, tot = capital, 0.0
    for w, r in zip(window_wallet, window_returns):
        tot += w * level / capital
        level *= 1 + r
    return tot


def summary() -> str:
    R = {v: json.load(open(os.path.join(OUT, v, "results.json"))) for v in VARIANTS if os.path.exists(os.path.join(OUT, v, "results.json"))}
    L = ["# pyramid-v1-no-hedge: spot-only ablation of Strategy v1 (post-hoc, one shot)", "",
         "Plan: `PLAN.md` (committed before any run). Same data span, windows and gates as Study 3 (`38ac222`); seen data, so every number is a calibration result, not a forecast. Hold-out not run.", "",
         HARVESTER + ".", ""]
    for v, r in R.items():
        chk = r["checks"]
        L.append(f"- {v}: runs {chk['runs']} / expected {chk['expected_runs']}, errors {len(chk['errors'])}, max |cashflow_gap| {chk['max_abs_gap']:.1e}, checks {'PASS' if S.checks_ok(chk) else 'FAIL'}")
    L.append("")
    for s in SYMBOLS:
        L += [f"## {s}", "", "| metric | " + " | ".join(LABEL[v] for v in R) + " | Hold X (0.5) |", "|---|" + "---|" * (len(R) + 1)]
        rows = {}
        for v, r in R.items():
            t2, g, t1 = r["tier2"][s], r["gates"][s], r["tier1"][s]
            m = t2["stitched"]
            days = sum(1 for _ in t2["window_returns"])
            yrs = max(t2["stitched"].get("days", 0) or 0, 0)
            oos_days = len(t2["window_returns"]) * 61.0
            ww = t2.get("window_wallet")
            swept = wallet_total(ww, t2["window_returns"]) if ww else None
            y = None if swept is None else swept / S.CAPITAL / (oos_days / 365.0)
            rows[v] = {
                "Total return": f"{m['return_pct']:.1f}%",
                "Cash-Flow Wallet swept (USDT)": "n/a" if swept is None else f"{swept:.0f}",
                "Simple annualized wallet yield": "n/a" if y is None else f"{y:.1%}",
                "Principal integrity ((equity - wallet) / capital, last-window chain)": "n/a" if swept is None else f"{(S.CAPITAL * (1 + m['return_pct'] / 100) - swept) / S.CAPITAL:.2f}",
                "Equity MDD": f"{m['eq_mdd']:.1%}", "DDR": m["ddr_text"], "Profit factor": f"{m['profit_factor']:.2f}",
                "WFE": "n/a" if t2["wfe"] is None else f"{t2['wfe']:.0f}%",
                "Stability (±15% W)": "pass" if g["stability_ok"] else "FAIL",
                "1.5x stress (Tier 1)": "pass" if g["cost_1.5x_ok"] else "FAIL",
                "Windows active / paused": f"{len(t2['picks']) - t2['flat_windows']} / {t2['flat_windows']}",
                "Tier-1 config": "yes" if g["tier1_config"] else "none",
                "OOS auto-rejects": "; ".join(g["oos_auto_rejects"]) or "pass",
                "ALL HARD GATES": "**GO**" if g["go"] else "NO-GO",
                "_hold": f"{t2['hold_x']['return_pct']:.1f}% / eqMDD {t2['hold_x']['eq_mdd']:.1%}"}
        first = next(iter(R))
        for k in rows[first]:
            if k == "_hold":
                continue
            L.append(f"| {k} | " + " | ".join(rows[v][k] for v in R) + " | " + (rows[first]["_hold"] if k == "Total return" else "") + " |")
        L.append("")
    L += ["## Decision", ""]
    for v, r in R.items():
        L.append(f"- {LABEL[v]}: GO coins = {', '.join(r['go_coins']) or 'none'}")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--variant", required=True, choices=list(VARIANTS))
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--limit", type=int, default=0)
    sub.add_parser("summary")
    a = ap.parse_args()
    if a.cmd == "run":
        run_variant(a.variant, a.workers, a.limit)
    else:
        md = summary()
        open(os.path.join(OUT, "SUMMARY.md"), "w").write(md)
        print(md)


if __name__ == "__main__":
    main()
