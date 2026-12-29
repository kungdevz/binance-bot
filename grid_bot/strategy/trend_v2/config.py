"""Trend v2 M1 – locked constants, run config (SHA-256 hash), spot exchange filters and the real-CSV guard.

Every constant comes from docs/TREND_V2_DUAL_MOMENTUM_SPEC.md. Changing one needs a user decision first. No sweeps.
"""
import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Optional

import pandas as pd

from grid_bot.core import filters as _filters
from grid_bot.core import plan_guard as _pg
from grid_bot.core.plan_guard import CsvRefused  # noqa: F401  (re-exported)

# ---- universe (tie-break order = this order) --------------------------------------------------------------------
UNIVERSE = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "LINKUSDT", "UNIUSDT", "AVAXUSDT", "NEARUSDT", "AAVEUSDT", "SUIUSDT")

# ---- daily indicators (spec section 2) --------------------------------------------------------------------------
MOM_SHORT_DAYS = 30
MOM_LONG_DAYS = 90
MOM_WEIGHT_SHORT = 0.50
MOM_WEIGHT_LONG = 0.50
SMA_DAYS = 100
ATR_DAYS = 14                   # Wilder, seeded by the simple mean of the first 14 true ranges
ANN_DAYS = 365                  # sigma_ann = sigma_30d * sqrt(365)
EVAL_HOUR_UTC = 23              # evaluate at the close of the 23:00 UTC bar, execute at the 00:00 UTC open
REBALANCE_WEEKDAY = 6           # Sunday (Monday = 0)
HOURS_PER_DAY = 24

# ---- allocation (spec section 3) --------------------------------------------------------------------------------
K_MAX = 2
SIGMA_TARGET = 0.30
VOL_BUDGET_PER_SLOT = SIGMA_TARGET / K_MAX     # 0.15
W_SLOT_MAX = 0.48                              # two slots at most 0.96, 4% cushion for fees and slippage
REBAL_BAND = 0.10                              # resize only if |w_target - w_current| > 0.10

# ---- stops, ledger, gates (spec sections 4-6; used from M2 / M3) --------------------------------------------------
ATR_STOP_MULT = 3.0             # Chandelier: peak since entry - 3.0 ATR_14d, ratcheted daily at 23:00 UTC, checked hourly
SWEEP_SHARE = 0.20              # of a positive realized cycle profit, capped by E_op - C_0
GATE_MDD = 0.20
GATE_MDD_STRESS = 0.22
GATE_IOP_MIN = 0.80
GATE_IOP_END = 1.00
GATE_CAGR = 0.15
GATE_CAGR_STRESS = 0.12
GATE_CALMAR = 1.00
GATE_PF = 1.50
GATE_PF_STRESS = 1.35
GATE_CONSERVATION = 1e-9

# ---- run settings (spec section 1) ------------------------------------------------------------------------------
TAKER_FEE = 0.001               # Binance TH Crypto/USDT, x cost_mult
SLIPPAGE = 0.0002               # per side, 2 bps, x cost_mult
R_EARN = 0.0                    # no Earn on Binance TH
COST_MULTS = (1.0, 1.5)
PERIODS = ("standard", "temporal")
CAPITAL = 10_000.0              # C_0 (assumption A1 of the spec README: total, not per coin; M2 confirms)
PLAN_SUFFIX = ("reports", "trend-v2-study", "PLAN.md")

# Constants that enter the config hash (a change of any value changes every hash).
LOCKED = {
    "mom_short_days": MOM_SHORT_DAYS, "mom_long_days": MOM_LONG_DAYS, "mom_weight_short": MOM_WEIGHT_SHORT,
    "mom_weight_long": MOM_WEIGHT_LONG, "sma_days": SMA_DAYS, "atr_days": ATR_DAYS, "ann_days": ANN_DAYS,
    "eval_hour_utc": EVAL_HOUR_UTC, "rebalance_weekday": REBALANCE_WEEKDAY, "k_max": K_MAX, "sigma_target": SIGMA_TARGET,
    "w_slot_max": W_SLOT_MAX, "rebal_band": REBAL_BAND, "atr_stop_mult": ATR_STOP_MULT, "sweep_share": SWEEP_SHARE,
    "taker_fee": TAKER_FEE, "slippage": SLIPPAGE, "r_earn": R_EARN, "capital": CAPITAL,
    "gates": {"mdd": GATE_MDD, "mdd_stress": GATE_MDD_STRESS, "iop_min": GATE_IOP_MIN, "iop_end": GATE_IOP_END, "cagr": GATE_CAGR,
              "cagr_stress": GATE_CAGR_STRESS, "calmar": GATE_CALMAR, "pf": GATE_PF, "pf_stress": GATE_PF_STRESS,
              "conservation": GATE_CONSERVATION},
}


@dataclass(frozen=True)
class TrendV2Config:
    """One frozen setting per run, hashed by content. `symbols` is an ordered subset of UNIVERSE (the order breaks ties)."""
    symbols: tuple = UNIVERSE
    period: str = "standard"        # "temporal": 2017-2021 filter history overrides (BNB tickSize 0.0001)
    cost_mult: float = 1.0

    def __post_init__(self):
        object.__setattr__(self, "symbols", tuple(self.symbols))
        if not self.symbols:
            raise ValueError("symbols must not be empty")
        it = iter(UNIVERSE)
        if len(set(self.symbols)) != len(self.symbols) or not all(s in it for s in self.symbols):
            raise ValueError(f"symbols must be an ordered subset of {UNIVERSE}, got {self.symbols}")
        if self.period not in PERIODS:
            raise ValueError(f"period must be one of {PERIODS}, got {self.period!r}")
        if self.cost_mult not in COST_MULTS:
            raise ValueError(f"cost_mult must be one of {COST_MULTS}, got {self.cost_mult}")

    @property
    def capital(self) -> float:
        return CAPITAL

    @property
    def f_taker(self) -> float:
        return TAKER_FEE * self.cost_mult

    @property
    def slippage(self) -> float:
        return SLIPPAGE * self.cost_mult

    def to_json(self) -> str:
        return json.dumps({"config": asdict(self), "locked": LOCKED}, sort_keys=True)

    def hash(self) -> str:
        return hashlib.sha256(self.to_json().encode()).hexdigest()


def exchange_filters(symbol: str, period: str = "standard") -> _filters.Filters:
    """Spot filters (step, min_qty, tick, min_notional) from the committed snapshot `grid_bot/core/spot_filters.json`."""
    if period not in PERIODS:
        raise ValueError(f"period must be one of {PERIODS}, got {period!r}")
    return _filters.get(symbol, "current" if period == "standard" else "temporal")


def plan_is_approved(plan_path: Optional[str]) -> bool:
    """True iff plan_path ends in reports/trend-v2-study/PLAN.md, exists, is tracked by git and has no local changes."""
    return _pg.plan_is_approved(plan_path, PLAN_SUFFIX)


def guard_path(path: str, plan_path: Optional[str] = None) -> None:
    _pg.guard_path(path, plan_path, PLAN_SUFFIX)


def load_hourly(path: str, plan_path: Optional[str] = None) -> pd.DataFrame:
    """Read an hourly OHLCV CSV (Time = bar open, UTC) after the guard passes."""
    return _pg.load_hourly(path, plan_path, PLAN_SUFFIX)
