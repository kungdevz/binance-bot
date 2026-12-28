"""Harvester R6 – metrics over the scored range and the 5 hard gates (per coin), verdicts and the R8 candidate ranking.

Gates (user thresholds, 2026-12-24): (1) combined equity MDD <= 25% (<= 20% stretch flag); (2) annualized realized cash yield
= wallet inflows / initial capital / scored years >= 8.0%; (3) final combined equity / initial capital >= 1.00; (4) at least 75%
of the active calendar months (>= 168 ACTIVE 1h bars in a UTC month) have wallet inflow > 0, and at least one active month must
exist; (5) the 1.5x cost run has yield >= 6.0% and MDD <= 25%.
v2.1 (user, 2026-12-25): the same five gates with yield >= 5.0% and stress yield >= 4.0% (`Gates` selected by the config version).
Verdict: GO = all 5; CONDITIONAL GO = temporal hold-out only, fails gate 1 (base and/or stress) and nothing else, with MDD < 40% and
below the hold-ceiling MDD on both runs (no calendar-year condition: the 2017-2021 span has several crashes); NO-GO otherwise.
"""
import math
from dataclasses import dataclass, field, replace
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .config import HarvesterConfig
from .session import ACTIVE, WAIT, run

MDD_LIMIT, MDD_STRETCH, MDD_COND = 0.25, 0.20, 0.40
YIELD_MIN, YIELD_STRESS_MIN, INTEGRITY_MIN = 0.08, 0.06, 1.00
CONSISTENCY_MIN, ACTIVE_MONTH_HOURS = 0.75, 168
ROLES = ("calibration", "cross_sectional", "temporal")


@dataclass(frozen=True)
class Gates:
    mdd: float
    yield_min: float
    integrity: float
    consistency: float
    stress_yield: float
    mdd_cond: float = MDD_COND


GATES_V20 = Gates(MDD_LIMIT, YIELD_MIN, INTEGRITY_MIN, CONSISTENCY_MIN, YIELD_STRESS_MIN)
GATES_V21 = Gates(0.25, 0.05, 1.00, 0.75, 0.04)
GATES = {"2.0": GATES_V20, "2.1": GATES_V21}


def gates_for(version: str) -> Gates:
    if version not in GATES:
        raise ValueError(f"unknown version {version!r}")
    return GATES[version]


def max_drawdown(curve) -> tuple:
    """(depth as a fraction of the running peak, index of the trough)."""
    c = np.asarray(curve, float)
    if len(c) == 0:
        return 0.0, 0
    peak = np.maximum.accumulate(c)
    dd = (peak - c) / np.where(peak > 0, peak, 1.0)
    j = int(np.argmax(dd))
    return float(dd[j]), j


def daily_returns(curve, times) -> np.ndarray:
    s = pd.Series(np.asarray(curve, float), index=pd.DatetimeIndex(times))
    d = s.groupby(s.index.normalize()).last()
    return d.pct_change().dropna().to_numpy()


def sharpe_sortino(curve, times) -> tuple:
    r = daily_returns(curve, times)
    if len(r) < 2:
        return 0.0, 0.0
    sd = r.std(ddof=1)
    sharpe = r.mean() / sd * math.sqrt(365) if sd > 0 else 0.0
    dd = math.sqrt(float(np.mean(np.minimum(r, 0.0) ** 2)))
    sortino = r.mean() / dd * math.sqrt(365) if dd > 0 else 0.0
    return float(sharpe), float(sortino)


def monthly(times, phase, inflow) -> pd.DataFrame:
    """Per UTC calendar month: bars, ACTIVE bars, wallet inflow, active flag (>= 168 ACTIVE bars)."""
    df = pd.DataFrame({"active": (np.asarray(phase) == ACTIVE).astype(int), "inflow": np.asarray(inflow, float)}, index=pd.DatetimeIndex(times))
    g = df.groupby(df.index.to_period("M")).agg(bars=("active", "size"), active_bars=("active", "sum"), inflow=("inflow", "sum"))
    g["active"] = g["active_bars"] >= ACTIVE_MONTH_HOURS
    return g


def hold_curve(close, capital: float, share: float, fee: float = 0.001, cost_mult: float = 1.0) -> np.ndarray:
    """share x capital in coin bought at the first scored close (taker fee in coin), the rest in USDT."""
    c = np.asarray(close, float)
    coin = share * capital / c[0] * (1 - fee * cost_mult)
    return (1 - share) * capital + coin * c


def compute(res: dict, cfg: HarvesterConfig) -> Dict[str, object]:
    """Metrics of one `session.run` result over the scored range [start:] only."""
    st = res["start"]
    tel, times, close = res["telemetry"], res["times"][st:], res["close"][st:]
    eq, phase, inflow = tel.combined_equity[st:], tel.phase[st:], tel.inflow[st:]
    n = len(eq)
    if n < 2:
        raise ValueError("scored range too short")
    years = n / (24 * 365)
    e, s = res["engine"], res["session"]
    mdd, j = max_drawdown(eq)
    hold = max_drawdown(hold_curve(close, cfg.capital, cfg.tier.ceiling, cfg.taker_fee, cfg.cost_mult))[0]
    mo = monthly(times, phase, inflow)
    act = mo[mo["active"]]
    pos = int((act["inflow"] > 0).sum())
    consistency = pos / len(act) if len(act) else 0.0
    inflows = float(inflow.sum())
    sharpe, sortino = sharpe_sortino(eq, times)
    final = float(eq[-1])
    last = float(close[-1])
    rc = [c for c in e.closes if getattr(c, "kind", "") == "rec" and c.bar >= st]
    rec_wallet = float(sum(c.to_wallet for c in rc))
    gap_losses = float(sum(c.realized for c in e.closes if c.taker and getattr(c, "kind", "") != "unlock" and c.realized < 0 and c.bar >= st))
    return {
        "years": years, "bars": n, "mdd": mdd, "mdd_stretch_ok": mdd <= MDD_STRETCH, "mdd_trough_time": str(pd.Timestamp(times[j])),
        "hold_ceiling_mdd": hold, "wallet_inflows": inflows, "cash_yield": inflows / cfg.capital / years,
        "final_equity": final, "integrity": final / cfg.capital, "cagr": (final / cfg.capital) ** (1 / years) - 1 if final > 0 else -1.0,
        "active_months": len(act), "inactive_months": int((~mo["active"]).sum()), "positive_active_months": pos, "consistency": consistency,
        "sharpe": sharpe, "sortino": sortino, "pct_wait": float((phase == WAIT).mean()), "hours_below_floor": s.hours["BELOW_FLOOR"],
        "gap_fill_losses": gap_losses, "gap_fill_closes": int(sum(c.taker and getattr(c, "kind", "") != "unlock" for c in e.closes if c.bar >= st)), "lots_held_end": e.lots_held(),
        "unrealized_end": float(e.coin_held() * last - e.cost_held()), "cycles": s.cycles, "sellouts": s.sellouts, "closes": len(e.closes),
        "sinking_unlocks": getattr(s, "sinking_unlocks", 0), "deficit_paid": getattr(s, "deficit_paid", 0.0),
        "unamortized_deficit": getattr(s, "unamortized_deficit", 0.0),
        "rec_hours": s.hours.get("REC_ACTIVE", 0), "rec_closes": len(rc), "rec_realized": float(sum(c.realized for c in rc)),
        "rec_inflow_share": rec_wallet / inflows if inflows > 0 else 0.0, "version": cfg.version,
        "cashflow_gap": float(res["cashflow_gap"]), "config_hash": cfg.hash(), "cost_mult": cfg.cost_mult,
        "monthly": {str(k): [int(v.active_bars), float(v.inflow), bool(v.active)] for k, v in mo.iterrows()},
    }


@dataclass
class Verdict:
    verdict: str
    gates: Dict[str, bool]
    values: Dict[str, float]
    notes: List[str] = field(default_factory=list)


def evaluate(base: dict, stress: dict, role: str = "calibration", gates: Optional[Gates] = None) -> Verdict:
    """Five gates and the verdict of one coin from its 1x metrics and its 1.5x stress metrics.
    Thresholds: `gates`, else those of base["version"] (v2.0 when the key is absent)."""
    if role not in ROLES:
        raise ValueError(f"unknown role {role!r}")
    G = gates or gates_for(base.get("version", "2.0"))
    g = {
        "g1_mdd": base["mdd"] <= G.mdd,
        "g2_yield": base["cash_yield"] >= G.yield_min,
        "g3_integrity": base["integrity"] >= G.integrity,
        "g4_consistency": base["active_months"] > 0 and base["consistency"] >= G.consistency,
        "g5_stress": stress["cash_yield"] >= G.stress_yield and stress["mdd"] <= G.mdd,
    }
    v = {"mdd": base["mdd"], "cash_yield": base["cash_yield"], "integrity": base["integrity"], "consistency": base["consistency"],
         "active_months": base["active_months"], "stress_yield": stress["cash_yield"], "stress_mdd": stress["mdd"]}
    notes = []
    if base["active_months"] == 0:
        notes.append("no active month: gate 4 fails")
    if all(g.values()):
        return Verdict("GO", g, v, notes)
    if role == "temporal":
        yield_ok = g["g2_yield"] and g["g3_integrity"] and g["g4_consistency"] and stress["cash_yield"] >= G.stress_yield
        breach_only_mdd = (not g["g1_mdd"] or stress["mdd"] > G.mdd)
        bounded = all(x["mdd"] < G.mdd_cond and x["mdd"] < x["hold_ceiling_mdd"] for x in (base, stress))
        if yield_ok and breach_only_mdd and bounded:
            notes.append("extreme-crash regime bounded (MDD < 40% and below the hold-ceiling MDD)")
            return Verdict("CONDITIONAL GO", g, v, notes)
        if yield_ok and breach_only_mdd:
            notes.append("MDD breach not bounded: MDD >= 40% or >= hold ceiling")
    return Verdict("NO-GO", g, v, notes)


def assess(df: pd.DataFrame, cfg: HarvesterConfig, role: str = "calibration", start_time=None, ind: Optional[pd.DataFrame] = None) -> dict:
    """Run the config at 1x and 1.5x costs on the same data and evaluate. Returns base / stress metrics and the verdict."""
    from .indicators21 import indicators_for
    ind = indicators_for(cfg, df) if ind is None else ind
    b = run(df, cfg, start_time=start_time, ind=ind)
    s = run(df, replace(cfg, cost_mult=1.5), start_time=start_time, ind=ind)
    base, stress = compute(b, cfg), compute(s, replace(cfg, cost_mult=1.5))
    return {"base": base, "stress": stress, "verdict": evaluate(base, stress, role, gates_for(cfg.version)), "runs": (b, s)}


def rank_candidates(results: Dict[str, Dict[str, Verdict]], base_metrics: Dict[str, Dict[str, dict]], tie_pp: float = 0.005) -> List[str]:
    """Eligible candidates (GO on every calibration coin of the tier), best first.

    results[name][coin] = Verdict; base_metrics[name][coin] = compute() dict. Score = mean cash yield over the coins; candidates
    within tie_pp (0.5 pp) of the best yield are ordered by lower mean MDD; remaining ties by name (deterministic).
    """
    elig = [n for n, vs in results.items() if vs and all(v.verdict == "GO" for v in vs.values())]
    if not elig:
        return []
    y = {n: float(np.mean([base_metrics[n][c]["cash_yield"] for c in results[n]])) for n in elig}
    m = {n: float(np.mean([base_metrics[n][c]["mdd"] for c in results[n]])) for n in elig}
    top = max(y.values())
    near = sorted([n for n in elig if top - y[n] <= tie_pp + 1e-12], key=lambda n: (m[n], -y[n], n))
    rest = sorted([n for n in elig if n not in near], key=lambda n: (-y[n], m[n], n))
    return near + rest
