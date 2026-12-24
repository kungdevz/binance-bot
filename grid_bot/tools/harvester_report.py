"""Harvester R7 – report tool (public market data only, backtest only).

    python -m grid_bot.tools.harvester_report run   --symbols BTCUSDT --role calibration --step 0.025 --k 0.5 --name harv_demo
    python -m grid_bot.tools.harvester_report sweep --symbols ETHUSDT BNBUSDT --role calibration --name harv_sweep [--workers 4]

`run` evaluates one config per coin (1x and 1.5x runs, gates, benchmarks, portfolio); `sweep` evaluates the 6 candidates of the
tier on the symbols and ranks them with the R6 rule. Files: reports/<name>/results.json, results.md, summary.md.
"""
from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from typing import List

import pandas as pd

from grid_bot.strategy.harvester import metrics as M
from grid_bot.strategy.harvester import report as R
from grid_bot.strategy.harvester.config import HarvesterConfig, candidates
from grid_bot.tools import harvester_data as H


def dataset(symbol: str, role: str) -> dict:
    for d in H.datasets():
        if d["symbol"] == symbol and d["role"] == role:
            return d
    raise SystemExit(f"no {role} dataset for {symbol}")


def load(symbol: str, role: str):
    d = dataset(symbol, role)
    df = pd.read_csv(d["path"], parse_dates=["Time"])
    return df, H.scored_range(df, role)[0]


def _run_job(a):
    symbol, role, step, k = a
    df, start = load(symbol, role)
    cfg = HarvesterConfig(symbol, step, k, period="temporal" if role == "temporal" else "current")
    return R.run_coin(df, cfg, role, start)


def _sweep_job(a):
    symbol, role, cfg = a
    df, start = load(symbol, role)
    out = M.assess(df, cfg, role, start)
    return symbol, cfg.hash(), cfg.step_pct, cfg.k, out["base"], out["verdict"]


def write(name: str, md: str, js: dict, summary: str) -> str:
    out = os.path.join("reports", name)
    os.makedirs(out, exist_ok=True)
    json.dump(js, open(os.path.join(out, "results.json"), "w"), indent=2, default=float)
    open(os.path.join(out, "results.md"), "w").write(md)
    open(os.path.join(out, "summary.md"), "w").write(summary)
    return out


def main(argv: List[str] = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("run", "sweep"):
        p = sub.add_parser(c)
        p.add_argument("--symbols", nargs="+", required=True)
        p.add_argument("--role", choices=["calibration", "cross_sectional", "temporal"], default="calibration")
        p.add_argument("--name", required=True)
        p.add_argument("--workers", type=int, default=1)
    sub.choices["run"].add_argument("--step", type=float, required=True)
    sub.choices["run"].add_argument("--k", type=float, default=0.0)
    a = ap.parse_args(argv)
    pool = ProcessPoolExecutor(max_workers=a.workers) if a.workers > 1 else None
    mapper = pool.map if pool else map
    if a.cmd == "run":
        recs = list(mapper(_run_job, [(s, a.role, a.step, a.k) for s in a.symbols]))
        port = R.portfolio(recs)
        md = R.to_markdown(a.name, recs, port)
        write(a.name, md, R.to_json(recs, port), f"# {a.name}\n\n{R.summary_line(recs)}\n\n" + md.split("## Strategy vs benchmarks")[0].split("## Verdicts and gates")[1])
        print(md)
        return
    jobs = [(s, a.role, c) for s in a.symbols for c in candidates(s, "temporal" if a.role == "temporal" else "current")]
    rows = list(mapper(_sweep_job, jobs))
    results, base = {}, {}
    for s, h, step, k, b, v in rows:
        n = f"step{step}_K{k}"
        results.setdefault(n, {})[s] = v
        base.setdefault(n, {})[s] = b
    order = M.rank_candidates(results, base)
    L = [f"# {a.name}: candidate sweep ({a.role})", "", f"Ranking (GO on every coin, then yield, 0.5 pp band → lower MDD): {order or 'none eligible'}", "",
         "| candidate | coin | verdict | MDD | yield | integrity | months ≥ 75% |", "|---|---|---|---|---|---|---|"]
    for n in sorted(results):
        for s, v in results[n].items():
            b = base[n][s]
            L.append(f"| {n} | {s} | {v.verdict} | {b['mdd']:.1%} | {b['cash_yield']:.2%} | {b['integrity']:.3f} | {b['consistency']:.0%} ({b['active_months']}) |")
    md = "\n".join(L) + "\n"
    write(a.name, md, {"ranking": order, "rows": [{"candidate": n, "coin": s, "verdict": v.verdict, "gates": v.gates, "base": {k: x for k, x in base[n][s].items() if k != "monthly"}}
                                                    for n in results for s, v in results[n].items()], "disclosure": R.DISCLOSURE}, md)
    print(md)


if __name__ == "__main__":
    main()
