"""Harvester R7 – report tool (public market data only, backtest only).

    python -m grid_bot.tools.harvester_report run   --symbols BTCUSDT --role calibration --step 0.025 --k 0.5 --name harv_demo
    python -m grid_bot.tools.harvester_report sweep --symbols ETHUSDT BNBUSDT --role calibration --name harv_sweep [--workers 4]
    ... --version 2.1   (v2.1 tiers, indicators and gates; default 2.0 keeps the R8 hashes and output)

`run` evaluates one config per coin (1x and 1.5x runs, gates, benchmarks, portfolio); `sweep` evaluates the 6 candidates of the
tier on the symbols and ranks them with the R6 rule. Files: reports/<name>/results.json, results.md, summary.md.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor
from typing import List

import pandas as pd

from grid_bot.strategy.harvester import metrics as M
from grid_bot.strategy.harvester import report as R
from grid_bot.strategy.harvester.config import HarvesterConfig, candidates
from grid_bot.strategy.harvester.tiers import CALIBRATION, tier_of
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
    symbol, role, step, k, version = a
    df, start = load(symbol, role)
    cfg = HarvesterConfig(symbol, step, k, period="temporal" if role == "temporal" else "current", version=version)
    return R.run_coin(df, cfg, role, start)


def _sweep_job(a):
    symbol, role, cfg = a
    df, start = load(symbol, role)
    out = M.assess(df, cfg, role, start)
    b, s, v = out["base"], out["stress"], out["verdict"]
    run1 = out["runs"][0]
    st = run1["start"]
    benches = {k: R.curve_summary(c, run1["times"][st:], cfg.capital) for k, c in R.bench_curves(run1["close"][st:], cfg).items()}
    entry_ok = not any(e[0] <= st for e in run1["session"].events if e[1] == "ENTER")
    return symbol, cfg.hash(), cfg.step_pct, cfg.k, b, s, v, benches, entry_ok


def plan_table(version: str = "2.0") -> list:
    """(tier, symbol, step_pct, k, config hash) of every calibration candidate: Tier A on BTC, Tier B on ETH and BNB."""
    return [(tier_of(s, version).name, s, c.step_pct, c.k, c.hash()) for tier, coins in (("A", CALIBRATION["A"]), ("B", CALIBRATION["B"]))
            for s in coins for c in candidates(s, version=version)]


def require_plan(plan_path: str, hashes: List[str]) -> str:
    """The calibration sweep refuses to run unless PLAN.md is tracked by git, has no uncommitted changes and lists every config hash."""
    if not os.path.isfile(plan_path):
        raise SystemExit(f"PLAN refused: {plan_path} not found")
    d, f = os.path.dirname(os.path.abspath(plan_path)), os.path.basename(plan_path)
    if subprocess.run(["git", "-C", d, "ls-files", "--error-unmatch", f], capture_output=True).returncode != 0:
        raise SystemExit(f"PLAN refused: {plan_path} is not tracked by git: commit it first")
    if subprocess.run(["git", "-C", d, "status", "--porcelain", "--", f], capture_output=True, text=True).stdout.strip():
        raise SystemExit(f"PLAN refused: {plan_path} has uncommitted changes")
    text = open(plan_path).read()
    missing = [h[:12] for h in hashes if h not in text]
    if missing:
        raise SystemExit(f"PLAN refused: config hashes not in the plan: {missing[:3]}")
    return subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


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
        p.add_argument("--version", choices=["2.0", "2.1"], default="2.0")
    sub.choices["sweep"].add_argument("--plan", required=True, help="committed PLAN.md listing every candidate config hash")
    sub.choices["run"].add_argument("--step", type=float, required=True)
    sub.choices["run"].add_argument("--k", type=float, default=0.0)
    a = ap.parse_args(argv)
    pool = ProcessPoolExecutor(max_workers=a.workers) if a.workers > 1 else None
    mapper = pool.map if pool else map
    if a.cmd == "run":
        recs = list(mapper(_run_job, [(s, a.role, a.step, a.k, a.version) for s in a.symbols]))
        port = R.portfolio(recs)
        md = R.to_markdown(a.name, recs, port)
        write(a.name, md, R.to_json(recs, port), f"# {a.name}\n\n{R.summary_line(recs)}\n\n" + md.split("## Strategy vs benchmarks")[0].split("## Verdicts and gates")[1])
        print(md)
        return
    tiers = {tier_of(s, a.version).name for s in a.symbols}
    if len(tiers) != 1:
        raise SystemExit("a sweep covers one tier: run Tier A and Tier B separately")
    tier = tiers.pop()
    period = "temporal" if a.role == "temporal" else "current"
    jobs = [(s, a.role, c) for s in a.symbols for c in candidates(s, period, a.version)]
    commit = require_plan(a.plan, [j[2].hash() for j in jobs])
    rows = list(mapper(_sweep_job, jobs))
    results, base, stress, bench, entry = {}, {}, {}, {}, True
    for s, h, step, k, b, st, v, bm, ok in rows:
        n = f"{tier}_step{step}_K{k}"
        results.setdefault(n, {})[s] = v
        base.setdefault(n, {})[s] = b
        stress.setdefault(n, {})[s] = st
        bench[s] = bm
        entry = entry and ok
    order = M.rank_candidates(results, base)
    gap = max(max(abs(b["cashflow_gap"]), abs(stress[n][s]["cashflow_gap"])) for n in base for s, b in base[n].items())
    frozen = None
    if order:
        step, k = [x for x in rows if f"{tier}_step{x[2]}_K{x[3]}" == order[0]][0][2:4]
        frozen = {"tier": tier, "candidate": order[0], "step_pct": step, "k": k,
                  "hashes": {s: HarvesterConfig(s, step, k, period=period, version=a.version).hash() for s in a.symbols}}
    p = lambda x, d=1: f"{x:.{d}%}"  # noqa: E731
    G = M.gates_for(a.version)
    vtag = "" if a.version == "2.0" else f", v{a.version}"
    L = [f"# {a.name}: candidate sweep (Tier {tier}, {a.role}{vtag})", "", f"PLAN commit `{commit[:10]}`. {R.DISCLOSURE}", "",
         f"**Selection** (GO on every coin, then mean yield, 0.5 pp band → lower mean MDD): "
         + (f"**{order[0]}** (step_pct {frozen['step_pct']}, K {frozen['k']}). Ranking: {order}" if order else "**none eligible: this tier is NO-GO and its hold-outs are not run.**"), "",
         "## Candidates: gates and failure modes", "",
         "| candidate | coin | verdict | MDD | yield | integrity | months ≥ 75% (active, positive) | stress yield / MDD | WAIT | below floor | lots held (unrealized) | gap-fill losses | cycles / sell-outs |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for n in sorted(results):
        for s, v in results[n].items():
            b, st = base[n][s], stress[n][s]
            g = v.gates
            fl = "".join("✓" if g[x] else "✗" for x in ("g1_mdd", "g2_yield", "g3_integrity", "g4_consistency", "g5_stress"))
            L.append(f"| {n} | {s} | {v.verdict} `{fl}` | {p(b['mdd'])} | {p(b['cash_yield'], 2)} | {b['integrity']:.3f} | {p(b['consistency'], 0)} ({b['active_months']}, {b['positive_active_months']}) | "
                     f"{p(st['cash_yield'], 2)} / {p(st['mdd'])} | {p(b['pct_wait'], 0)} | {b['hours_below_floor']} h ({p(b['hours_below_floor'] / b['bars'], 0)}) | "
                     f"{b['lots_held_end']} ({b['unrealized_end']:.0f}) | {b['gap_fill_losses']:.1f} | {b['cycles']} / {b['sellouts']} |")
    if a.version != "2.0":
        L += ["", "## Recycler and sinking fund (1× run)", "", "| candidate | coin | recycler hours | recycler closes | recycler realized | share of wallet inflow | unlocks | deficit paid | unamortized |",
              "|---|---|---|---|---|---|---|---|---|"]
        for n in sorted(results):
            for s in results[n]:
                b = base[n][s]
                L.append(f"| {n} | {s} | {b['rec_hours']} | {b['rec_closes']} | {b['rec_realized']:.1f} | {p(b['rec_inflow_share'])} | {b['sinking_unlocks']} | "
                         f"{b['deficit_paid']:.1f} | {b['unamortized_deficit']:.1f} |")
    L += ["", f"Gate flags in order: MDD ≤ {G.mdd:.0%}, yield ≥ {G.yield_min:.0%}, integrity ≥ {G.integrity:.2f}, months ≥ {G.consistency:.0%}, "
          f"1.5× stress (yield ≥ {G.stress_yield:.0%}, MDD ≤ {G.mdd:.0%}).", "",
          "## Benchmarks (informational, same scored bars, 10,000 USDT)", "", "| coin | hold X_init return / MDD | hold ceiling return / MDD | buy&hold return / MDD |", "|---|---|---|---|"]
    for s, bm in bench.items():
        L.append(f"| {s} | " + " | ".join(f"{p(bm[x]['return'])} / {p(bm[x]['mdd'])}" for x in R.BENCH) + " |")
    L += ["", "## Run checks", "", f"runs {2 * len(jobs)} (candidates × coins × 2 costs), errors 0, max |cashflow_gap| {gap:.1e} USDT, entry before scoring: {'none' if entry else 'FOUND'} → "
          f"{'PASS' if gap <= 0.01 and entry else 'FAIL'}", ""]
    md = "\n".join(L) + "\n"
    write(a.name, md, {"plan_commit": commit, "version": a.version, "tier": tier, "ranking": order, "frozen": frozen, "disclosure": R.DISCLOSURE,
                       "rows": [{"candidate": n, "coin": s, "verdict": v.verdict, "gates": v.gates, "notes": v.notes,
                                 "base": {k: x for k, x in base[n][s].items() if k != "monthly"},
                                 "stress": {k: x for k, x in stress[n][s].items() if k != "monthly"}}
                                for n in results for s, v in results[n].items()], "benchmarks": bench}, md)
    print(md)


if __name__ == "__main__":
    main()
