"""Barbell portfolio v1 (B2): continuous Sleeve A (Pyramid) + Sleeve B (Harvester v2.1 x3), synchronized hourly aggregator, unified gates.

Backtest only, public market data only, no parameter search. Post-hoc verification on the seen span 2021-11-22 -> 2025-12-15 (end exclusive).

    python -m grid_bot.tools.barbell_report hashes                                   # config hashes to list in PLAN.md
    python -m grid_bot.tools.barbell_report run --plan reports/barbell-portfolio-v1/PLAN.md [--workers 4]

Sleeve A: BTCUSDT Pyramid, 40,000 USDT, X 0.30, 15% idle (below_d="hedge", hedge_enabled=False), W168 k2.0 K0.2 c0.65 ADX 25/22, 80% sweep.
Sleeve B: Harvester v2.1, 20,000 USDT each: BTCUSDT (Tier A, step 0.025), ETHUSDT and BNBUSDT (Tier B, step 0.040), K 0.5, 80% sweep.
Earn overlay (earn_apr): hourly accrual (apr / 8760) on the Sleeve B safety buffer, swept to the wallet at each UTC month end.
"""
from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from grid_bot.strategy.harvester import session as HS
from grid_bot.strategy.harvester.config import HarvesterConfig
from grid_bot.strategy.harvester.indicators21 import indicators_for
from grid_bot.strategy.harvester.metrics import max_drawdown
from grid_bot.strategy.pyramid.config import PyramidConfig
from grid_bot.strategy.pyramid.session import run_backtest
from grid_bot.tools.pyramid_data import CALIB_START

OUT = os.path.join("reports", "barbell-portfolio-v1")
DATA = os.environ.get("BARBELL_DATA", "data")      # worktree: BARBELL_DATA=../../data (CSVs stay in the main checkout)
END = pd.Timestamp("2025-12-15 00:00:00")          # exclusive; later rows of the calibration files are dropped at load
CAPITAL = 100_000.0
EARN_APRS = (0.0, 0.035)
ACTIVE_MONTH_HOURS = 168
HOURS_PER_YEAR = 24 * 365

GATES = dict(mdd=0.25, op_ratio=0.75, integrity=1.00, yield_min=0.06, stress_yield=0.045, consistency=0.80)

A_CAPITAL = 40_000.0
A_KW = dict(capital=A_CAPITAL, x=0.30, w=168, k=2.0, k_buy=0.2, k_sell=0.2, c_atr=0.65, adx_lock=25.0, adx_unlock=22.0,
            below_d="hedge", hedge_enabled=False, margin_reserve=0.15, profit_to_wallet=0.80)
B_COINS = (("BTCUSDT", 0.025), ("ETHUSDT", 0.040), ("BNBUSDT", 0.040))
B_CAPITAL, B_K = 20_000.0, 0.5
FORBIDDEN = ("holdout", "harv_xs")                 # hold-out files are never opened


# ---- configs --------------------------------------------------------------------------------------------------
def config_a(cost_mult: float = 1.0) -> PyramidConfig:
    return PyramidConfig(**A_KW, cost_mult=cost_mult)


def config_b(symbol: str, cost_mult: float = 1.0) -> HarvesterConfig:
    step = dict(B_COINS)[symbol]
    return HarvesterConfig(symbol, step, B_K, capital=B_CAPITAL, version="2.1", cost_mult=cost_mult)


def all_hashes() -> Dict[str, str]:
    h = {"A_1.0x": config_a(1.0).hash(), "A_1.5x": config_a(1.5).hash()}
    for s, _ in B_COINS:
        h[f"B_{s}_1.0x"] = config_b(s, 1.0).hash()
        h[f"B_{s}_1.5x"] = config_b(s, 1.5).hash()
    return h


# ---- data (calibration files only, cut at END) ----------------------------------------------------------------
def _read(path: str) -> pd.DataFrame:
    if any(f in os.path.basename(path) for f in FORBIDDEN):
        raise ValueError(f"hold-out file refused: {path}")
    df = pd.read_csv(path, parse_dates=["Time"])
    df = df[df["Time"] < END].reset_index(drop=True)
    if df["Time"].max() >= END:
        raise ValueError("rows at or after END survived the cut")
    return df


def load_spot(symbol: str) -> pd.DataFrame:
    return _read(os.path.join(DATA, f"{symbol}_1h_pyr_calib.csv"))


def load_perp(symbol: str) -> pd.DataFrame:
    return _read(os.path.join(DATA, f"{symbol}_PERP_1h_1857d.csv"))


# ---- sleeve runners: reduce one engine run to hourly arrays ---------------------------------------------------
def sleeve_a_series(res: dict, df: pd.DataFrame) -> dict:
    """Operating equity (everything but the Cash-Flow Wallet), cumulative wallet, active flag (grid running: S1/S2/S3), buffer."""
    i0 = res["start"]
    eq, wal = res["equity"], res["wallet"]
    state = res["rec"]["state"]
    return {"times": df["Time"].to_numpy()[i0:], "op": (eq - wal)[i0:], "wallet": wal[i0:], "active": ((state >= 1) & (state <= 3))[i0:],
            "buffer": np.zeros(len(df) - i0), "capital": A_CAPITAL}


def run_sleeve_a(cost_mult: float) -> dict:
    df, perp = load_spot("BTCUSDT"), load_perp("BTCUSDT")
    cfg = config_a(cost_mult)
    res = run_backtest(df, cfg, "BTCUSDT", start_time=CALIB_START, record=True, perp=perp)
    out = sleeve_a_series(res, df)
    s = res["session"]
    out.update(name="A:BTCUSDT", cashflow_gap=float(res["cashflow_gap"]), config_hash=cfg.hash(),
               extra={"hours": {k: int(v) for k, v in res["hours"].items()}, "upper_resets": s.upper_resets, "lower_resets": s.lower_resets,
                      "returns": s.returns, "sales": len(s.main.sales), "fees": float(s.fees_total()), "hedge_opened": bool(s.hedge.is_open) if s.hedge else False,
                      "idle_reserve": A_CAPITAL * A_KW["margin_reserve"]})
    return out


def sleeve_b_series(res: dict, cfg: HarvesterConfig) -> dict:
    st, tel = res["start"], res["telemetry"]
    return {"times": res["times"][st:], "op": tel.operating_equity[st:], "wallet": tel.wallet[st:], "active": (tel.phase[st:] == HS.ACTIVE),
            "buffer": np.full(len(res["times"]) - st, cfg.tier.buffer * cfg.capital), "capital": cfg.capital}


def run_sleeve_b(symbol: str, cost_mult: float) -> dict:
    df = load_spot(symbol)
    cfg = config_b(symbol, cost_mult)
    res = HS.run(df, cfg, start_time=CALIB_START, ind=indicators_for(cfg, df))
    out = sleeve_b_series(res, cfg)
    s, e = res["session"], res["engine"]
    out.update(name=f"B:{symbol}", cashflow_gap=float(res["cashflow_gap"]), config_hash=cfg.hash(),
               extra={"cycles": s.cycles, "sellouts": s.sellouts, "unlocks": s.sinking_unlocks, "closes": len(e.closes), "hours": dict(s.hours),
                      "lots_held_end": e.lots_held(), "buffer_usdt": cfg.tier.buffer * cfg.capital})
    return out


def _job(a):
    kind, symbol, cm = a
    return (kind, symbol, cm, run_sleeve_a(cm) if kind == "A" else run_sleeve_b(symbol, cm))


# ---- aggregator (pure post-processing) ------------------------------------------------------------------------
def synchronize(sleeves: List[dict], end: pd.Timestamp = END) -> pd.DatetimeIndex:
    """Common hourly index: from the latest first bar of any sleeve to END (exclusive)."""
    start = max(pd.Timestamp(s["times"][0]) for s in sleeves)
    return pd.date_range(start, end - pd.Timedelta(hours=1), freq="h")


def align(s: dict, idx: pd.DatetimeIndex) -> dict:
    """Reindex one sleeve to the common index (forward fill over data gaps; wallet inflow stays 0 inside a gap)."""
    t = pd.DatetimeIndex(s["times"])
    out = {k: pd.Series(np.asarray(s[k], float), index=t).reindex(idx, method="ffill").to_numpy(float) for k in ("op", "wallet", "buffer")}
    out["active"] = pd.Series(np.asarray(s["active"], bool), index=t).reindex(idx, method="ffill").fillna(False).to_numpy(bool)
    out["wallet"] = out["wallet"] - out["wallet"][0]      # wallet counted from the common start
    out["capital"] = s["capital"]
    out["name"] = s.get("name", "")
    return out


def earn_interest(buffer: np.ndarray, idx: pd.DatetimeIndex, apr: float) -> tuple:
    """(accrued-not-yet-swept balance per bar, cumulative swept-to-wallet per bar, sweep per bar). Hourly simple interest, swept at UTC month end."""
    n = len(idx)
    hourly = buffer * apr / HOURS_PER_YEAR
    month = idx.to_period("M")
    last_of_month = np.r_[month[1:] != month[:-1], True]
    accrued, swept = np.zeros(n), np.zeros(n)
    acc = tot = 0.0
    for i in range(n):
        acc += hourly[i]
        if last_of_month[i]:
            tot += acc
            acc = 0.0
        accrued[i], swept[i] = acc, tot
    return accrued, swept, np.diff(swept, prepend=0.0)


def monthly_table(idx: pd.DatetimeIndex, comps: List[dict], inflow: np.ndarray) -> pd.DataFrame:
    """Per UTC month: wallet inflow and active flag (any component with >= 168 active bars)."""
    df = pd.DataFrame({f"a{i}": c["active"].astype(int) for i, c in enumerate(comps)}, index=idx)
    df["inflow"] = inflow
    g = df.groupby(df.index.to_period("M")).agg({**{c: "sum" for c in df.columns if c != "inflow"}, "inflow": "sum"})
    g["active"] = (g[[c for c in g.columns if c.startswith("a")]] >= ACTIVE_MONTH_HOURS).any(axis=1)
    return g


def aggregate(sleeves: List[dict], apr: float, scope: str = "B_buffer", end: pd.Timestamp = END) -> dict:
    """Portfolio metrics on the synchronized hourly ledger. scope: "B_buffer" (primary) or "B_buffer+A_reserve" (informational)."""
    idx = synchronize(sleeves, end)
    comps = [align(s, idx) for s in sleeves]
    cap = sum(c["capital"] for c in comps)
    op = sum(c["op"] for c in comps)
    wallet_eng = sum(c["wallet"] for c in comps)
    buffer = np.sum([c["buffer"] for c, s in zip(comps, sleeves) if s["name"].startswith("B:")] + [np.zeros(len(idx))], axis=0)
    if scope == "B_buffer+A_reserve":
        buffer = buffer + sum(s.get("extra", {}).get("idle_reserve", 0.0) for s in sleeves)
    elif scope != "B_buffer":
        raise ValueError(f"unknown scope {scope!r}")
    accrued, swept, sweep = earn_interest(buffer, idx, apr)
    wallet = wallet_eng + swept
    combined = op + wallet + accrued
    years = len(idx) / HOURS_PER_YEAR
    mdd, j = max_drawdown(combined)
    mdd_op, _ = max_drawdown(op)
    ratio = op / cap
    inflow = np.diff(wallet_eng, prepend=0.0) + sweep
    mo = monthly_table(idx, comps, inflow)
    act = mo[mo["active"]]
    pos = int((act["inflow"] > 0).sum())
    per = []
    for c, s in zip(comps, sleeves):
        eq = c["op"] + c["wallet"]
        m, _ = max_drawdown(eq)
        per.append({"name": c["name"], "capital": c["capital"], "wallet": float(c["wallet"][-1]), "yield": float(c["wallet"][-1] / c["capital"] / years),
                    "mdd": m, "final_operating": float(c["op"][-1]), "integrity": float(eq[-1] / c["capital"]), "min_op_ratio": float((c["op"] / c["capital"]).min()),
                    "active_share": float(c["active"].mean()), "cashflow_gap": s.get("cashflow_gap", 0.0), "config_hash": s.get("config_hash", ""), **s.get("extra", {})})
    return {"apr": apr, "scope": scope, "start": str(idx[0]), "end": str(idx[-1] + pd.Timedelta(hours=1)), "bars": len(idx), "years": years,
            "mdd": mdd, "mdd_trough": str(idx[j]), "mdd_operating": mdd_op, "min_op_ratio": float(ratio.min()), "min_op_ratio_time": str(idx[int(np.argmin(ratio))]),
            "integrity": float(combined[-1] / cap), "final_operating": float(op[-1]), "wallet_engines": float(wallet_eng[-1]), "earn_interest": float(swept[-1]),
            "earn_accrued_unswept": float(accrued[-1]), "wallet_total": float(wallet[-1]), "yield": float(wallet[-1] / cap / years),
            "active_months": len(act), "positive_active_months": pos, "consistency": pos / len(act) if len(act) else 0.0,
            "earn_buffer_mean": float(buffer.mean()), "sleeves": per,
            "monthly": {str(k): [float(v["inflow"]), bool(v["active"])] for k, v in mo.iterrows()}}


def evaluate(base: Dict[float, dict], stress: Dict[float, dict], gates: Optional[dict] = None) -> dict:
    """Unified gate verdict. base / stress: aggregate() result per earn_apr (primary scope). Every earn_apr must pass."""
    G = gates or GATES
    f = lambda d, fn: all(fn(m) for m in d.values())  # noqa: E731
    g = {"g1_mdd": f(base, lambda m: m["mdd"] <= G["mdd"]),
         "g2_operating": f(base, lambda m: m["min_op_ratio"] >= G["op_ratio"] and m["integrity"] >= G["integrity"]),
         "g3_yield": f(base, lambda m: m["yield"] >= G["yield_min"]),
         "g4_consistency": f(base, lambda m: m["active_months"] > 0 and m["consistency"] >= G["consistency"]),
         "g5_stress": f(stress, lambda m: m["yield"] >= G["stress_yield"] and m["mdd"] <= G["mdd"])}
    return {"verdict": "GO" if all(g.values()) else "NO-GO", "gates": g}


# ---- study ----------------------------------------------------------------------------------------------------
def run_study(workers: int = 1) -> dict:
    jobs = [("A", "BTCUSDT", cm) for cm in (1.0, 1.5)] + [("B", s, cm) for s, _ in B_COINS for cm in (1.0, 1.5)]
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            done = list(ex.map(_job, jobs))
    else:
        done = [_job(j) for j in jobs]
    by_cost = {cm: [r for _, _, c, r in done if c == cm] for cm in (1.0, 1.5)}
    for cm in by_cost:                                   # sleeve order: A first, then B in B_COINS order
        by_cost[cm].sort(key=lambda r: (not r["name"].startswith("A"), r["name"]))
    base = {a: aggregate(by_cost[1.0], a) for a in EARN_APRS}
    stress = {a: aggregate(by_cost[1.5], a) for a in EARN_APRS}
    info = {"base_with_A_reserve_earn": aggregate(by_cost[1.0], 0.035, "B_buffer+A_reserve"),
            "stress_with_A_reserve_earn": aggregate(by_cost[1.5], 0.035, "B_buffer+A_reserve")}
    gap = max(abs(r["cashflow_gap"]) for rs in by_cost.values() for r in rs)
    return {"base": base, "stress": stress, "info": info, "verdict": evaluate(base, stress), "max_abs_cashflow_gap": gap, "hashes": all_hashes()}


def require_plan(plan_path: str) -> str:
    from grid_bot.tools.harvester_report import require_plan as rp
    return rp(plan_path, list(all_hashes().values()))


def _p(x: float, d: int = 1) -> str:
    return f"{x:.{d}%}"


def summary_md(st: dict, commit: str) -> str:
    G = GATES
    L = ["# barbell-portfolio-v1: Sleeve A (Pyramid, BTCUSDT) + Sleeve B (Harvester v2.1, BTC/ETH/BNB), continuous, 100,000 USDT", "",
         f"PLAN commit `{commit[:10]}` (committed before this run). **Post-hoc verification on the seen span {st['base'][0.0]['start'][:10]} -> {st['base'][0.0]['end'][:10]}**: "
         "Study 3, the no-hedge ablation and the harvester calibrations were read before this plan, so every number is a calibration result, not a forecast. "
         "No hold-out file was opened (2017-2021, 8 unseen Tier B altcoins, 2025-12-22 -> 2026-12-22); rows of the calibration files after the end date are dropped at load.", "",
         "Continuous capital with realistic notional sizing (40,000 / 20,000 USDT per engine) differs on purpose from Study 3's 2-month 1,000 USDT reset windows.", "",
         f"## Verdict: **{st['verdict']['verdict']}**", "", "| gate | threshold | result |", "|---|---|---|"]
    thr = {"g1_mdd": f"combined equity MDD <= {_p(G['mdd'], 0)}", "g2_operating": f"operating ratio >= {G['op_ratio']:.2f} throughout and final integrity >= {G['integrity']:.2f}",
           "g3_yield": f"annualized wallet yield >= {_p(G['yield_min'])} at earn_apr 0.00 and 0.035", "g4_consistency": f">= {_p(G['consistency'], 0)} of active months with positive net wallet inflow",
           "g5_stress": f"1.5x fee + slippage: yield >= {_p(G['stress_yield'])} and MDD <= {_p(G['mdd'], 0)}"}
    for k, v in st["verdict"]["gates"].items():
        L.append(f"| {k} | {thr[k]} | {'PASS' if v else 'FAIL'} |")
    L += ["", f"Run checks: max |cashflow_gap| over all sleeves {st['max_abs_cashflow_gap']:.1e} USDT.", "", "## Portfolio", "",
          "| run | earn_apr | wallet total | yield | MDD (combined) | MDD (operating) | min op ratio | integrity | active months | positive | consistency | earn interest |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, d in (("1.0x", st["base"]), ("1.5x", st["stress"])):
        for a, m in d.items():
            L.append(f"| {name} | {a:.3f} | {m['wallet_total']:,.0f} | {_p(m['yield'], 2)} | {_p(m['mdd'])} | {_p(m['mdd_operating'])} | {m['min_op_ratio']:.3f} | {m['integrity']:.3f} | "
                     f"{m['active_months']} | {m['positive_active_months']} | {_p(m['consistency'], 0)} | {m['earn_interest']:,.0f} |")
    for name, m in (("1.0x", st["info"]["base_with_A_reserve_earn"]), ("1.5x", st["info"]["stress_with_A_reserve_earn"])):
        L.append(f"| {name}, earn also on Sleeve A 6,000 idle (info only) | 0.035 | {m['wallet_total']:,.0f} | {_p(m['yield'], 2)} | {_p(m['mdd'])} | {_p(m['mdd_operating'])} | {m['min_op_ratio']:.3f} | {m['integrity']:.3f} | "
                 f"{m['active_months']} | {m['positive_active_months']} | {_p(m['consistency'], 0)} | {m['earn_interest']:,.0f} |")
    L += ["", f"Earn base (primary) = Sleeve B safety buffer, mean {st['base'][0.0]['earn_buffer_mean']:,.0f} USDT. Min operating ratio at {st['base'][0.0]['min_op_ratio_time']}; MDD trough at {st['base'][0.0]['mdd_trough']}.", ""]
    for name, d in (("1.0x", st["base"]), ("1.5x", st["stress"])):
        L += [f"## Per sleeve ({name}, earn_apr 0.00)", "", "| sleeve | capital | wallet | wallet yield | MDD (own combined) | min op ratio | integrity | active share | cashflow gap |", "|---|---|---|---|---|---|---|---|---|"]
        for s in d[0.0]["sleeves"]:
            L.append(f"| {s['name']} | {s['capital']:,.0f} | {s['wallet']:,.0f} | {_p(s['yield'], 2)} | {_p(s['mdd'])} | {s['min_op_ratio']:.3f} | {s['integrity']:.3f} | {_p(s['active_share'], 0)} | {s['cashflow_gap']:.1e} |")
        L.append("")
    a1 = st["base"][0.0]["sleeves"][0]
    L += ["## Sleeve A details (1.0x)", "", f"hours by phase {a1['hours']}; upper resets {a1['upper_resets']}, lower resets {a1['lower_resets']}, returns {a1['returns']}, sales {a1['sales']}, fees {a1['fees']:,.0f}, hedge opened: {a1['hedge_opened']}.", "",
          "## Sleeve B details (1.0x)", "", "| coin | cycles | sell-outs | unlocks | closes | lots held at end |", "|---|---|---|---|---|---|"]
    for s in st["base"][0.0]["sleeves"][1:]:
        L.append(f"| {s['name']} | {s['cycles']} | {s['sellouts']} | {s['unlocks']} | {s['closes']} | {s['lots_held_end']} |")
    return "\n".join(L) + "\n"


def main(argv: List[str] = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("hashes")
    r = sub.add_parser("run")
    r.add_argument("--plan", required=True)
    r.add_argument("--workers", type=int, default=1)
    a = ap.parse_args(argv)
    if a.cmd == "hashes":
        for k, v in all_hashes().items():
            print(k, v)
        return
    commit = require_plan(a.plan)
    st = run_study(a.workers)
    md = summary_md(st, commit)
    os.makedirs(OUT, exist_ok=True)
    json.dump({"plan_commit": commit, **st}, open(os.path.join(OUT, "results.json"), "w"), indent=2, default=float)
    open(os.path.join(OUT, "SUMMARY.md"), "w").write(md)
    print(md)


if __name__ == "__main__":
    main()
