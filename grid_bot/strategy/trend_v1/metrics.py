"""Trend v1 T3 – run metrics and the 5 hard gates (spec section 6). Pure functions of a RunResult / telemetry."""
import math
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

from . import config as C

YEAR = pd.Timedelta(days=365)
HOUR = pd.Timedelta(hours=1)


def _mdd(values: np.ndarray, start: float) -> float:
    v = np.r_[start, values]
    peak = np.maximum.accumulate(v)
    return float(np.max((peak - v) / peak))


def _cagr(start: float, end: float, years: float) -> float:
    if years <= 0 or start <= 0 or end <= 0:
        return -1.0 if end <= 0 and start > 0 else 0.0
    return float((end / start) ** (1.0 / years) - 1.0)


def _pf(pnl: np.ndarray) -> float:
    win, loss = pnl[pnl > 0].sum(), -pnl[pnl < 0].sum()
    if loss > 0:
        return float(win / loss)
    return math.inf if win > 0 else 0.0


def buy_and_hold(frames: Dict[str, pd.DataFrame], c0: float, score_from=None) -> Tuple[float, float]:
    """(CAGR, MDD): c0 split equally over the coins at the first scored open, no fees, no rebalance, valued on closes."""
    syms = list(frames)
    df0 = frames[syms[0]].sort_values("Time").reset_index(drop=True)
    start = 0 if score_from is None else int(np.searchsorted(pd.DatetimeIndex(df0["Time"]), pd.Timestamp(score_from)))
    value = np.zeros(len(df0) - start)
    for s in syms:
        d = frames[s].sort_values("Time").reset_index(drop=True).iloc[start:]
        value += (c0 / len(syms) / d["Open"].iloc[0]) * d["Close"].to_numpy(float)
    years = (df0["Time"].iloc[-1] + HOUR - df0["Time"].iloc[start]) / YEAR
    return _cagr(c0, float(value[-1]), years), _mdd(value, c0)


def run_metrics(res, frames: Optional[Dict[str, pd.DataFrame]] = None, score_from=None) -> dict:
    """Metrics of a RunResult over the bars with time >= score_from (all bars when None)."""
    tel = res.tel
    first = 0 if score_from is None else int(np.searchsorted(pd.DatetimeIndex(tel["time"]), pd.Timestamp(score_from)))
    if first >= len(tel):
        raise ValueError("no scored bars")
    sc = tel.iloc[first:]
    start_eq = res.capital if first == 0 else float(tel["e_total"].iloc[first - 1])
    years = (sc["time"].iloc[-1] + HOUR - sc["time"].iloc[0]) / YEAR
    end_eq = float(sc["e_total"].iloc[-1])
    cagr = _cagr(start_eq, end_eq, years)
    mdd = _mdd(sc["e_total"].to_numpy(float), start_eq)
    if mdd > 0:
        calmar = cagr / mdd
    else:
        calmar = math.inf if cagr > 0 else 0.0

    def delta(col):
        return float(sc[col].iloc[-1] - (tel[col].iloc[first - 1] if first else 0.0))

    t0 = sc["time"].iloc[0]
    tr = [t for _, t in res.trades if t.exit_time >= t0]
    pnl = np.array([t.pi_net for t in tr], float)
    r = np.array([t.r_multiple for t in tr], float)
    wins, losses = r[pnl > 0], r[pnl < 0]
    avg_win = float(wins.mean()) if len(wins) else 0.0
    avg_loss = float(losses.mean()) if len(losses) else 0.0
    if avg_loss < 0:
        payoff = avg_win / abs(avg_loss)
    else:
        payoff = math.inf if avg_win > 0 else 0.0
    wallet = float(sc["w_cf"].iloc[-1])
    out = dict(
        cost_mult=res.cost_mult, r_earn=res.r_earn, config_hash=res.config_hash, years=float(years),
        total_net_cagr=cagr, core_mdd=mdd, i_op_min=float(sc["i_op"].min()), i_op_end=float(sc["i_op"].iloc[-1]),
        calmar_ratio=calmar, profit_factor=_pf(pnl), win_rate=float((pnl > 0).mean()) if len(pnl) else 0.0,
        avg_win_r=avg_win, avg_loss_r=avg_loss, payoff_ratio=payoff, trade_count=len(tr),
        time_in_market_pct=float((sc["n_long"] > 0).mean() * 100.0), wallet_end=wallet,
        annualized_wallet_yield=wallet / res.capital / years if years > 0 else 0.0,
        earn_swept=delta("earn_swept_cum"), bonus_3r_swept=delta("bonus_swept_cum"),
        max_book_gap=float(tel["book_gap"].max()), max_coin_gap=float(tel["coin_gap"].max()), errors=len(res.errors),
        buy_and_hold_cagr=None, buy_and_hold_mdd=None)
    if frames is not None:
        out["buy_and_hold_cagr"], out["buy_and_hold_mdd"] = buy_and_hold(frames, res.capital, score_from)
    return out


def gates(base: dict, stress: dict) -> dict:
    """The 5 hard gates. `base`: cost_mult 1.0 and r_earn 0.0 (Binance TH, no Earn); `stress`: cost_mult 1.5 (same r_earn). GO needs all five."""
    if base["cost_mult"] != 1.0 or base["r_earn"] != C.R_EARN:
        raise ValueError("base run must be cost_mult 1.0 and r_earn 0.0")
    if stress["cost_mult"] != 1.5:
        raise ValueError("stress run must be cost_mult 1.5")
    g1 = base["core_mdd"] <= C.GATE_MDD and stress["core_mdd"] <= C.GATE_MDD_STRESS
    g2 = base["i_op_min"] >= C.GATE_IOP_MIN and base["i_op_end"] >= C.GATE_IOP_END
    g3 = base["total_net_cagr"] >= C.GATE_CAGR and stress["total_net_cagr"] >= C.GATE_CAGR_STRESS
    g4 = (base["calmar_ratio"] >= C.GATE_CALMAR and base["profit_factor"] >= C.GATE_PF
          and stress["profit_factor"] >= C.GATE_PF_STRESS)
    g5 = all(m["max_book_gap"] <= C.GATE_CONSERVATION and m["max_coin_gap"] <= C.GATE_CONSERVATION and m["errors"] == 0
             for m in (base, stress))
    out = {"g1_mdd": bool(g1), "g2_iop": bool(g2), "g3_cagr": bool(g3), "g4_calmar_pf": bool(g4),
           "g5_conservation": bool(g5)}
    out["go"] = all(out.values())
    return out
