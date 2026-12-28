"""Harvester R7 – informational benchmarks, per-coin records and the equal-weight portfolio summary.

Benchmarks are never gates: hold X_init (15% / 10% coin), hold ceiling (60% / 40%) and 100% buy-and-hold, each bought at the first
scored close with the taker fee in coin and held, over the same scored bars as the strategy. The portfolio is the equal-weight
average of the coins over their common scored window (each coin rebased to its own capital at the window start); it is a summary,
not a gate. Every report carries the survivorship / data-reuse disclosure.
"""
import math
from dataclasses import replace
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from . import metrics as M
from .config import HarvesterConfig

DISCLOSURE = (
    "Survivorship bias: the Tier B list was fixed in 2026 from coins that are in today's top 10 by market cap; coins that failed are "
    "absent. Data reuse: the 2021-11 → 2026-12 span (BTC, ETH, BNB) was used by earlier studies; SUI is scored from its listing plus "
    "100 days. Results are calibration or hold-out figures of a backtest, not estimates of live performance."
)
BENCH = ("hold_x_init", "hold_ceiling", "buy_hold")


def curve_summary(curve, times, capital: float) -> dict:
    """final equity, return, CAGR, MDD, Sharpe, Sortino of one equity curve."""
    c = np.asarray(curve, float)
    years = len(c) / (24 * 365)
    mdd, _ = M.max_drawdown(c)
    sh, so = M.sharpe_sortino(c, times)
    final = float(c[-1])
    return {"final": final, "return": final / capital - 1, "cagr": (final / capital) ** (1 / years) - 1 if final > 0 and years > 0 else -1.0,
            "mdd": mdd, "sharpe": sh, "sortino": so}


def bench_curves(close, cfg: HarvesterConfig) -> Dict[str, np.ndarray]:
    """The three informational benchmark curves over the scored bars (close[start:])."""
    shares = {"hold_x_init": cfg.tier.x_init, "hold_ceiling": cfg.tier.ceiling, "buy_hold": 1.0}
    return {k: M.hold_curve(close, cfg.capital, s, cfg.taker_fee) for k, s in shares.items()}


def run_coin(df: pd.DataFrame, cfg: HarvesterConfig, role: str, start_time=None) -> dict:
    """Assess one coin (1x and 1.5x runs), build its benchmarks and a JSON-friendly record. Curves are kept under `_curves`."""
    out = M.assess(df, cfg, role, start_time)
    b, s, v = out["base"], out["stress"], out["verdict"]
    run1 = out["runs"][0]
    st = run1["start"]
    times, close = run1["times"][st:], run1["close"][st:]
    tel = run1["telemetry"]
    benches = {k: curve_summary(c, times, cfg.capital) for k, c in bench_curves(close, cfg).items()}
    sess = run1["session"]
    checks = {"cashflow_gap": max(abs(b["cashflow_gap"]), abs(s["cashflow_gap"])),
              "entry_before_scoring": bool(any(e[0] <= st for e in sess.events if e[1] == "ENTER")),
              "errors": 0}
    checks["ok"] = checks["cashflow_gap"] <= 0.01 and not checks["entry_before_scoring"] and checks["errors"] == 0
    return {"symbol": cfg.symbol, "role": role, "tier": cfg.tier.name, "config": {"step_pct": cfg.step_pct, "k": cfg.k, "capital": cfg.capital},
            "config_hash": cfg.hash(), "scored_from": str(pd.Timestamp(times[0])), "scored_to": str(pd.Timestamp(times[-1])),
            "verdict": v.verdict, "gates": v.gates, "gate_values": v.values, "notes": v.notes, "base": b, "stress": s,
            "benchmarks": benches, "checks": checks,
            "_curves": {"times": times, "combined": tel.combined_equity[st:], "inflow": tel.inflow[st:], "close": close,
                        "bench": bench_curves(close, cfg), "capital": cfg.capital}}


def portfolio(records: List[dict]) -> Optional[dict]:
    """Equal-weight summary over the common scored window; None with fewer than 2 coins or no overlap."""
    recs = [r for r in records if "_curves" in r]
    if len(recs) < 2:
        return None
    lo = max(pd.Timestamp(r["_curves"]["times"][0]) for r in recs)
    hi = min(pd.Timestamp(r["_curves"]["times"][-1]) for r in recs)
    if hi <= lo:
        return None
    parts, bparts, inflow, cap = [], {k: [] for k in BENCH}, 0.0, 0.0
    idx = None
    for r in recs:
        c = r["_curves"]
        t = pd.DatetimeIndex(c["times"])
        m = (t >= lo) & (t <= hi)
        idx = t[m] if idx is None else idx.intersection(t[m])
    for r in recs:
        c = r["_curves"]
        t = pd.DatetimeIndex(c["times"])
        sel = np.isin(t, idx)
        e = np.asarray(c["combined"], float)[sel]
        parts.append(e / e[0] * c["capital"])                   # rebased to the coin's capital at the window start
        for k in BENCH:
            b = np.asarray(c["bench"][k], float)[sel]
            bparts[k].append(b / b[0] * c["capital"])
        inflow += float(np.asarray(c["inflow"], float)[sel].sum())
        cap += c["capital"]
    eq = np.mean(parts, axis=0)
    capital = cap / len(recs)
    years = len(idx) / (24 * 365)
    out = {"coins": [r["symbol"] for r in recs], "from": str(idx[0]), "to": str(idx[-1]), "bars": int(len(idx)), "years": years,
           "wallet_inflows": inflow, "cash_yield": inflow / cap / years, "integrity": float(eq[-1] / capital),
           **{k: v for k, v in curve_summary(eq, idx, capital).items()},
           "benchmarks": {k: curve_summary(np.mean(v, axis=0), idx, capital) for k, v in bparts.items()},
           "verdicts": {r["symbol"]: r["verdict"] for r in recs}}
    return out


def _p(x, d=1):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}%}"


def to_markdown(name: str, records: List[dict], port: Optional[dict]) -> str:
    vers = {r["base"].get("version", "2.0") for r in records} or {"2.0"}
    G = M.gates_for(vers.pop()) if len(vers) == 1 else M.GATES_V20
    L = [f"# {name}: harvester report", "", f"*{DISCLOSURE}*", "",
         "Benchmarks are informational only (never gates): hold X_init, hold ceiling (tier ceiling: 60% / 40% in v2.0, 45% / 40% in v2.1) and 100% buy-and-hold from the first scored close.", "",
         "## Verdicts and gates", "",
         f"| coin | tier | role | verdict | MDD ≤ {G.mdd:.0%} | yield ≥ {G.yield_min:.0%} | integrity ≥ 1 | months ≥ 75% | 1.5× stress | MDD | yield | integrity | active months (pos) |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    ok = lambda g: "pass" if g else "FAIL"  # noqa: E731
    for r in records:
        g, b = r["gates"], r["base"]
        L.append(f"| {r['symbol']} | {r['tier']} | {r['role']} | **{r['verdict']}** | {ok(g['g1_mdd'])} | {ok(g['g2_yield'])} | {ok(g['g3_integrity'])} | "
                 f"{ok(g['g4_consistency'])} | {ok(g['g5_stress'])} | {_p(b['mdd'])} | {_p(b['cash_yield'], 2)} | {b['integrity']:.3f} | "
                 f"{b['active_months']} ({b['positive_active_months']}) |")
    L += ["", "## Strategy vs benchmarks (same scored bars, 10,000 USDT each)", "",
          "| coin | strategy return | MDD | hold X_init return / MDD | hold ceiling return / MDD | buy&hold return / MDD |", "|---|---|---|---|---|---|"]
    for r in records:
        b, k = r["base"], r["benchmarks"]
        L.append(f"| {r['symbol']} | {_p(r['base']['integrity'] - 1)} | {_p(b['mdd'])} | "
                 + " | ".join(f"{_p(k[x]['return'])} / {_p(k[x]['mdd'])}" for x in BENCH) + " |")
    L += ["", "## Counters and run checks", "",
          "| coin | cycles | sell-outs | closes | WAIT | below floor (h) | gap-fill losses | lots held (unrealized) | stress yield / MDD | cash gap | checks |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in records:
        b, s, c = r["base"], r["stress"], r["checks"]
        L.append(f"| {r['symbol']} | {b['cycles']} | {b['sellouts']} | {b['closes']} | {_p(b['pct_wait'], 0)} | {b['hours_below_floor']} | "
                 f"{b['gap_fill_losses']:.1f} | {b['lots_held_end']} ({b['unrealized_end']:.0f}) | {_p(s['cash_yield'], 2)} / {_p(s['mdd'])} | "
                 f"{c['cashflow_gap']:.1e} | {'OK' if c['ok'] else 'FAIL'} |")
    L += ["", "## Monthly wallet inflow (USDT; * = active month, ≥ 168 ACTIVE bars)", ""]
    for r in records:
        mo = r["base"]["monthly"]
        L.append(f"- **{r['symbol']}**: " + ", ".join(f"{k} {v[1]:.0f}{'*' if v[2] else ''}" for k, v in mo.items()))
    if port:
        L += ["", f"## Equal-weight portfolio of {len(port['coins'])} coins (common window {port['from'][:10]} → {port['to'][:10]}, informational)", "",
              "| series | return | CAGR | MDD | Sharpe |", "|---|---|---|---|---|",
              f"| strategy (yield {_p(port['cash_yield'], 2)}/yr, integrity {port['integrity']:.3f}) | {_p(port['return'])} | {_p(port['cagr'])} | {_p(port['mdd'])} | {port['sharpe']:.2f} |"]
        for k in BENCH:
            x = port["benchmarks"][k]
            L.append(f"| {k} | {_p(x['return'])} | {_p(x['cagr'])} | {_p(x['mdd'])} | {x['sharpe']:.2f} |")
    L += ["", "Config hashes: " + ", ".join(f"{r['symbol']} {r['config_hash'][:12]}" for r in records), ""]
    return "\n".join(L) + "\n"


def to_json(records: List[dict], port: Optional[dict]) -> dict:
    """Records without the raw curves."""
    return {"disclosure": DISCLOSURE, "coins": [{k: v for k, v in r.items() if k != "_curves"} for r in records], "portfolio": port}


def summary_line(records: List[dict]) -> str:
    c = {}
    for r in records:
        c[r["verdict"]] = c.get(r["verdict"], 0) + 1
    return ", ".join(f"{k} {v}" for k, v in sorted(c.items()))
