"""Trend v1 breadth study: arm configs, extra metrics, validation overlays (V1 bootstrap, V2 slippage Monte Carlo, V3 jackknife)
and the decisive B1 gates. Pure functions of configs and run results; no I/O. Spec `.kiro/specs/trend-v1-breadth/`, plan
`reports/trend-v1-breadth/PLAN.md`. The signal, stop, exit, fee and slippage constants of `trend_v1` are not touched here.
"""
import math
from typing import Dict, List, Optional
import numpy as np
import pandas as pd
from . import config as C

BASE4 = C.PORTFOLIO_SYMBOLS
ADDED = ("XRPUSDT", "UNIUSDT", "NEARUSDT", "AAVEUSDT")          # the 4 coins added in B1
SUI = "SUIUSDT"
THIN = ("UNIUSDT", "AAVEUSDT", SUI)                              # thin Binance TH books: w_max_thin
COHORT_SYMBOLS = {"B1": BASE4 + ADDED, "B2": BASE4 + ADDED + (SUI,)}
CAPITAL = 40_000.0
W_MAX_THIN = 0.08                                                # 3,200 USDT of 40,000
SLOTS, HEAT_CEILING, HEAT_R = 4, 6, 4.0
RISKS = (0.01, 0.02)
COSTS = (1.0, 1.5)
ARMS = ("A0", "A1", "A2")
ARM_TITLE = {"A0": "baseline_4c", "A1": "breadth_slot_cap", "A2": "breadth_open_heat"}
SEED = 20261230
BOOT_TRIALS, BLOCK_DAYS = 5000, 30
MC_TRIALS, MC_LOW, MC_HIGH = 1000, 2.0, 6.0
HEAT_TOL = 1e-9


def arm_config(arm: str, cohort: str, risk: float, cost: float, drop: Optional[str] = None) -> C.TrendV1Config:
    """A0: the 4-coin portfolio of the closed study (existing hash at risk 0.01). A1: breadth, 4 slots. A2: breadth, heat cap
    4.0 x risk_per_trade with a ceiling of 6 slots. `drop` removes one added coin (jackknife)."""
    if arm == "A0":
        return C.TrendV1Config(mode="portfolio", symbols=BASE4, period="standard", r_earn=C.R_EARN, cost_mult=cost, risk_per_trade=risk)
    if arm not in ("A1", "A2"):
        raise ValueError(f"unknown arm {arm!r}")
    syms = tuple(s for s in COHORT_SYMBOLS[cohort] if s != drop)
    thin = tuple(s for s in THIN if s in syms)
    return C.TrendV1Config(mode="breadth", symbols=syms, period="standard", r_earn=C.R_EARN, cost_mult=cost, risk_per_trade=risk,
                           capital_override=CAPITAL, max_open_slots=SLOTS if arm == "A1" else HEAT_CEILING,
                           heat_cap_r=None if arm == "A1" else HEAT_R, w_max_thin=W_MAX_THIN, thin_symbols=thin)


# ---- extra metrics ---------------------------------------------------------------------------------------------
def scored_slice(res, score_from) -> pd.DataFrame:
    tel = res.tel
    first = int(np.searchsorted(pd.DatetimeIndex(tel["time"]), pd.Timestamp(score_from)))
    return tel.iloc[first:]


def extra_metrics(res, m: dict, score_from) -> dict:
    """trades per year, capital utilization (time-weighted mean of held value / E_op over scored bars), max concurrent positions."""
    sc = scored_slice(res, score_from)
    util = float((sc["held_value"] / sc["e_op"]).mean())
    return {"trades_per_year": m["trade_count"] / m["years"] if m["years"] > 0 else 0.0, "utilization": util,
            "max_concurrent": int(sc["n_long"].max()), "rejects": dict(getattr(res, "rejects", {}) or {})}


def daily_returns(res, score_from) -> np.ndarray:
    """Daily simple returns of E_total over the scored bars (the last bar of each UTC day; the first return starts at the
    equity before the first scored bar)."""
    tel = res.tel
    first = int(np.searchsorted(pd.DatetimeIndex(tel["time"]), pd.Timestamp(score_from)))
    sc = tel.iloc[first:]
    start_eq = res.capital if first == 0 else float(tel["e_total"].iloc[first - 1])
    eq = sc.groupby(pd.DatetimeIndex(sc["time"]).normalize())["e_total"].last().to_numpy(float)
    prev = np.r_[start_eq, eq[:-1]]
    return eq / prev - 1.0


# ---- V1: joint moving-block bootstrap --------------------------------------------------------------------------
def block_bootstrap_mdd(returns: np.ndarray, trials: int = BOOT_TRIALS, block: int = BLOCK_DAYS, seed: int = SEED,
                        chunk: int = 500) -> np.ndarray:
    """Core-MDD distribution of the equity path rebuilt from moving blocks of `block` consecutive days of the portfolio
    daily returns (all coins resampled jointly, because every day's return is the whole book's), same length as the
    original. Deterministic for a given seed."""
    r = np.asarray(returns, float)
    n = len(r)
    if n < block:
        raise ValueError(f"need at least {block} daily returns, got {n}")
    rng = np.random.default_rng(seed)
    nb = -(-n // block)
    offs = np.arange(block)
    out = np.empty(trials)
    for a in range(0, trials, chunk):
        b = min(trials, a + chunk)
        starts = rng.integers(0, n - block + 1, size=(b - a, nb))
        idx = (starts[:, :, None] + offs[None, None, :]).reshape(b - a, nb * block)[:, :n]
        eq = np.cumprod(1.0 + r[idx], axis=1)
        eq = np.concatenate([np.ones((b - a, 1)), eq], axis=1)
        peak = np.maximum.accumulate(eq, axis=1)
        out[a:b] = ((peak - eq) / peak).max(axis=1)
    return out


# ---- V2: altcoin slippage Monte Carlo --------------------------------------------------------------------------
def mc_multipliers(config_index: int, trial: int) -> Dict[str, float]:
    """Slippage factor Uniform(2.0, 6.0) per added coin, deterministic per (config, trial) and independent of worker order."""
    rng = np.random.default_rng([SEED, config_index, trial])
    return dict(zip(ADDED, (float(x) for x in rng.uniform(MC_LOW, MC_HIGH, size=len(ADDED)))))


# ---- gates -----------------------------------------------------------------------------------------------------
def _ok(m: dict) -> bool:
    return m["max_book_gap"] <= C.GATE_CONSERVATION and m["max_coin_gap"] <= C.GATE_CONSERVATION and m["errors"] == 0


def arm_gates(b: dict, s: dict, b0: dict, s0: dict, boot_b: float, boot_s: float, mc_b_p25: float, mc_s_p25: float,
              jk: List[dict]) -> dict:
    """Decisive B1 gates for one breadth arm at one risk level. `b`/`s` = 1.0x/1.5x metrics (with extra metrics merged in),
    `b0`/`s0` = matched baseline. `jk` = one dict per dropped coin: {drop, b, s} (metrics at 1.0x and 1.5x)."""
    hard = {
        "core_mdd": b["core_mdd"] <= 0.20 and s["core_mdd"] <= 0.22,
        "bootstrap_mdd95": boot_b <= 0.25 and boot_s <= 0.30,
        "i_op": b["i_op_min"] >= 0.85 and s["i_op_min"] >= 0.80 and b["i_op_end"] >= 1.00,
        "profit_factor": b["profit_factor"] >= 1.30 and s["profit_factor"] >= 1.20,
        "conservation": _ok(b) and _ok(s),
    }
    jk_pass = [bool(j["b"]["total_net_cagr"] >= b0["total_net_cagr"] and j["s"]["total_net_cagr"] >= s0["total_net_cagr"]
                    and j["b"]["core_mdd"] <= b0["core_mdd"] + 0.03 and j["s"]["core_mdd"] <= s0["core_mdd"] + 0.04) for j in jk]
    uplift = {
        "trades_per_year": b["trades_per_year"] >= 1.4 * b0["trades_per_year"],
        "utilization": b["utilization"] > b0["utilization"],
        "cagr_1.0x": b["total_net_cagr"] >= b0["total_net_cagr"],
        "cagr_1.5x": s["total_net_cagr"] >= s0["total_net_cagr"],
        "mc_p25_cagr": mc_b_p25 >= b0["total_net_cagr"] and mc_s_p25 >= s0["total_net_cagr"],
        "mdd_vs_baseline": b["core_mdd"] <= b0["core_mdd"] + 0.03 and s["core_mdd"] <= s0["core_mdd"] + 0.04,
        "jackknife_3_of_4": sum(jk_pass) >= 3,
    }
    return {"hard": {k: bool(v) for k, v in hard.items()}, "uplift": {k: bool(v) for k, v in uplift.items()},
            "jackknife_pass": dict(zip([j["drop"] for j in jk], jk_pass)),
            "pass": bool(all(hard.values()) and all(uplift.values()))}


def pick_winner(passing: Dict[str, float]) -> Optional[str]:
    """Among passing arms, the higher 1.5x Calmar wins; ties go to A1 (the simpler rule). `passing` = {arm: calmar_1.5x}."""
    if not passing:
        return None
    return sorted(passing, key=lambda a: (-passing[a], a))[0]


def percentile(x, q: float) -> float:
    return float(np.percentile(np.asarray(x, float), q))
