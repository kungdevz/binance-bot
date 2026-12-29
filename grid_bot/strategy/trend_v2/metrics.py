"""Trend v2 M2 - metrics and the five hard gates (spec sections 7 and M2 rules). r_earn = 0.0."""
import math
from typing import Mapping, Optional, Sequence
import numpy as np
import pandas as pd
from . import config as C
SECONDS_PER_YEAR = 365.0 * 86400.0
def _cagr(e_start: float, e_end: float, years: float) -> float:
    if e_start <= 0 or years <= 0:
        return float("nan")
    if e_end <= 0:
        return -1.0
    return (e_end / e_start) ** (1.0 / years) - 1.0
def _mdd(e: np.ndarray) -> float:
    if len(e) == 0:
        return 0.0
    peak = np.maximum.accumulate(e)
    return float(np.max((peak - e) / peak))
def profit_factor(pis: Sequence[float]) -> float:
    wins = sum(p for p in pis if p > 0)
    losses = abs(sum(p for p in pis if p < 0))
    if wins == 0:
        return 0.0
    return math.inf if losses == 0 else wins / losses
def calmar(cagr: float, mdd: float) -> float:
    if mdd == 0:
        return math.inf if cagr > 0 else 0.0
    return cagr / mdd
def years_of(first_ts: pd.Timestamp, last_ts: pd.Timestamp) -> float:
    return ((last_ts - first_ts).total_seconds() + 3600.0) / SECONDS_PER_YEAR
def benchmark(frames: Mapping[str, pd.DataFrame], first_ts: pd.Timestamp, last_ts: pd.Timestamp) -> dict:
    """Equal-weight buy and hold (no costs, no rebalance) over the coins already listed at first_ts. Closes carried forward."""
    idx = pd.DatetimeIndex(sorted(set().union(*[set(df["Time"]) for df in frames.values()])))
    idx = idx[(idx >= first_ts) & (idx <= last_ts)]
    cols = []
    for s, df in frames.items():
        if df["Time"].min() > first_ts:
            continue
        c = df.set_index("Time")["Close"].sort_index()
        c = c[~c.index.duplicated()].reindex(c.index.union(idx)).ffill().reindex(idx)
        cols.append(c / c.iloc[0])
    if not cols or len(idx) == 0:
        return dict(bh_cagr=float("nan"), bh_mdd=float("nan"), bh_coins=0)
    eq = pd.concat(cols, axis=1).mean(axis=1).to_numpy()
    yrs = years_of(idx[0], idx[-1])
    return dict(bh_cagr=_cagr(1.0, float(eq[-1]), yrs), bh_mdd=_mdd(eq), bh_coins=len(cols))
def compute_metrics(result, score_from: Optional[pd.Timestamp] = None, frames: Optional[Mapping[str, pd.DataFrame]] = None) -> dict:
    tel = result.telemetry
    c0 = C.CAPITAL
    sf = pd.Timestamp(score_from) if score_from is not None else tel.index[0]
    sc = tel[tel.index >= sf]
    if len(sc) == 0:
        raise ValueError("no scored bars")
    before = tel[tel.index < sf]
    e_start = float(before["e_total"].iloc[-1]) if len(before) else c0
    w_start = float(before["w_cf"].iloc[-1]) if len(before) else 0.0
    years = years_of(sc.index[0], sc.index[-1])
    e_end, eop_end, w_end = float(sc["e_total"].iloc[-1]), float(sc["e_op"].iloc[-1]), float(sc["w_cf"].iloc[-1])
    cagr = _cagr(e_start, e_end, years)
    mdd = _mdd(sc["e_total"].to_numpy(float))
    pis = [c.pi_cycle for c in result.cycles if c.exit_ts >= sf]
    m = dict(years=years, e_start=e_start, e_total_end=e_end, total_net_cagr=cagr, core_mdd=mdd,
             i_op_min=float((sc["e_op"] / c0).min()), i_op_end=eop_end / c0, calmar_ratio=calmar(cagr, mdd),
             profit_factor=profit_factor(pis), n_cycles=len(pis), wallet_end=w_end,
             annualized_wallet_yield=(w_end - w_start) / c0 / years,
             max_book_gap=float(tel["book_gap"].max()), max_coin_gap=float(tel["coin_gap"].max()), n_errors=len(result.errors))
    if frames is not None:
        m.update(benchmark(frames, sc.index[0], sc.index[-1]))
    return m
def gates(base: dict, stress: dict) -> dict:
    """G1 MDD, G2 operating index (base), G3 CAGR, G4 Calmar and profit factor, G5 conservation and zero errors (both runs)."""
    g = {
        "G1": base["core_mdd"] <= C.GATE_MDD and stress["core_mdd"] <= C.GATE_MDD_STRESS,
        "G2": base["i_op_min"] >= C.GATE_IOP_MIN and base["i_op_end"] >= C.GATE_IOP_END,
        "G3": base["total_net_cagr"] >= C.GATE_CAGR and stress["total_net_cagr"] >= C.GATE_CAGR_STRESS,
        "G4": base["calmar_ratio"] >= C.GATE_CALMAR and base["profit_factor"] >= C.GATE_PF and stress["profit_factor"] >= C.GATE_PF_STRESS,
        "G5": all(r["max_book_gap"] <= C.GATE_CONSERVATION and r["max_coin_gap"] <= C.GATE_CONSERVATION and r["n_errors"] == 0
                  for r in (base, stress)),
    }
    g = {k: bool(v) for k, v in g.items()}
    g["pass"] = all(g.values())
    return g