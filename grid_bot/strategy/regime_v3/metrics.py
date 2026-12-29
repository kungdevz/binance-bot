"""Regime v3.0 R3 – run metrics and the Step 7 acceptance gates (D7). Pure functions of session telemetry. Boundaries inclusive.

Hard gates: (1) core MDD <= 25.0%; (2) I_op >= 0.80 at every scored bar and >= 1.00 at the end; (3) wallet yield >= 6.5%/yr
at 1.0x; (4) >= 90% positive months over all full scored UTC months (>= 672 scored hours, WAIT / BEAR months included);
(5) at 1.5x: wallet yield >= 5.0%/yr and MDD <= 25.0%. Informational: MDD <= 20.0%, yield >= 8.0%, active-month share.
Wallet yield = W_cf_end / C_0 x 8760 / scored hours (simple annual rate).
"""
from typing import Dict

import numpy as np
import pandas as pd

from . import config as C


def max_drawdown(equity) -> float:
    x = np.asarray(equity, float)
    if len(x) == 0:
        return float("nan")
    peak = np.maximum.accumulate(x)
    return float(np.max(1.0 - x / peak))


def monthly(tel: pd.DataFrame) -> pd.DataFrame:
    m = pd.DatetimeIndex(tel["time"]).to_period("M")
    g = tel.groupby(m)
    out = pd.DataFrame({"hours": g.size(), "inflow": g["inflow"].sum(), "active": g["active"].any()})
    out["full"] = out["hours"] >= C.FULL_MONTH_HOURS
    out["positive"] = out["inflow"] > 0
    return out


def run_metrics(tel: pd.DataFrame, c0: float, pod=None) -> Dict[str, float]:
    """Core metrics; with `pod` (AlphaPod) also its trade statistics. Core MDD excludes V_alpha (swept cash in W_cf counts)."""
    hours = len(tel)
    mo = monthly(tel)
    full = mo[mo["full"]]
    act = full[full["active"]]
    w_end = float(tel["w_cf"].iloc[-1]) if hours else 0.0
    out = {
        "hours": hours,
        "mdd": max_drawdown(tel["equity_core"]),
        "i_op_min": float(tel["i_op"].min()),
        "i_op_end": float(tel["i_op"].iloc[-1]),
        "wallet_end": w_end,
        "wallet_yield": w_end / c0 * C.HOURS_PER_YEAR / hours if hours else float("nan"),
        "wallet_one_way": bool((tel["inflow"] >= -1e-12).all()),
        "months_full": int(len(full)),
        "months_positive": int(full["positive"].sum()),
        "positive_share": float(full["positive"].mean()) if len(full) else float("nan"),
        "active_months": int(len(act)),
        "active_positive_share": float(act["positive"].mean()) if len(act) else float("nan"),
        "max_book_gap": float(tel["book_gap"].abs().max()),
        "max_coin_gap": float(tel["coin_gap"].abs().max()),
    }
    if "combined_equity" in tel:
        out["combined_mdd"] = max_drawdown(tel["combined_equity"])
        out["combined_equity_end"] = float(tel["combined_equity"].iloc[-1])
    if "v_alpha" in tel:
        out["v_alpha_end"] = float(tel["v_alpha"].iloc[-1])
    st = pod.stats() if pod is not None else {"alpha_trades": 0, "alpha_win_rate": float("nan"), "alpha_net_pnl": 0.0,
                                               "alpha_swept_to_wallet": 0.0}
    out.update(st)
    return out


def gates(base: Dict[str, float], stress: Dict[str, float]) -> Dict[str, bool]:
    """base / stress: `run_metrics` of the 1.0x and 1.5x runs. NaN never passes."""
    g = {
        "G1_mdd": base["mdd"] <= C.GATE_MDD,
        "G2_integrity": base["i_op_min"] >= C.GATE_IOP_MIN and base["i_op_end"] >= C.GATE_IOP_END,
        "G3_yield": base["wallet_yield"] >= C.GATE_YIELD,
        "G4_positive_months": base["positive_share"] >= C.GATE_POSITIVE_MONTHS,
        "G5_stress": stress["wallet_yield"] >= C.GATE_STRESS_YIELD and stress["mdd"] <= C.GATE_STRESS_MDD,
    }
    g = {k: bool(v) for k, v in g.items()}
    g["all_hard"] = all(g.values())
    g["info_mdd"] = bool(base["mdd"] <= C.INFO_MDD)
    g["info_yield"] = bool(base["wallet_yield"] >= C.INFO_YIELD)
    return g
