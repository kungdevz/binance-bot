"""Regime v3.0 R1 – fixed constants (manual, zero sweeps), run config and the hold-out path guard.

Every constant comes from `docs/NEXT_GEN_CASHFLOW_GRID_V3_MANUAL.md` or the user decisions D1–D8 (spec README).
Changing one needs a user decision recorded in the spec README first.
"""
import hashlib
import json
import os
from dataclasses import asdict, dataclass
from typing import Optional

import pandas as pd

# ---- indicator windows (manual §2.1, D4) ------------------------------------------------------------------------
VWAP_7D_HOURS = 168
VWAP_28D_HOURS = 672
ATR_N = 14                      # Wilder period for ATR_1d (daily bars) and ATR_1w (completed 7-day bars)
SMA_DAYS = 120
ER_DAYS = 14
DONCHIAN_DAYS = 20
MAYER_TRIGGER = 1.50            # mu = 0.50 if Close > 1.50 x SMA120d
MAYER_MU_HIGH = 0.50

# ---- regime rules (manual §2.2, resolved 2026-12-28) -----------------------------------------------------------
EVAL_HOUR_UTC = 23              # evaluate at the close of the 23:00 UTC bar, execute at the 00:00 UTC open
BEAR_SMA_RATIO = 0.92           # bear: Close < 0.92 x SMA120d and D_ATR_1w < -1.20 ...
BEAR_D_ATR_1W = -1.20
BEAR_CONFIRM_DAYS = 2           # ... on 2 consecutive evaluated daily closes
ENTRY_D_ATR_1W = -0.80          # WAIT -> HARVEST: (Close >= SMA120d or D_ATR_1w >= -0.80) and ER <= 0.30 and -2.0 <= D_ATR_1d <= 0
ENTRY_ER_MAX = 0.30
ENTRY_D_ATR_1D_MIN = -2.0
ENTRY_D_ATR_1D_MAX = 0.0
FREEZE_ER = 0.45                # HARVEST -> FREEZE: ER > 0.45 or D_ATR_1d < -2.20
FREEZE_D_ATR_1D = -2.20
UNFREEZE_ER = 0.35              # FREEZE -> HARVEST: ER <= 0.35 and D_ATR_1d >= -1.80
UNFREEZE_D_ATR_1D = -1.80

# ---- ladder and skew (manual §3, D2) ---------------------------------------------------------------------------
M_RUNGS = 9                     # downside geometric rungs
D_MAX = 0.18                    # deepest rung at P_0 x (1 - 0.18)
K_SLOPE = 0.5                   # linear pyramid slope of the rung weights
X_INIT_SHARE = 0.20             # initial taker base position, share of C_alloc (D2)
N_UPSIDE_LOTS = 3               # static upside LIMIT_SELL lots (D2)
DELTA_BASE_MIN = 0.022          # delta_base = max(0.022, 0.60 x ATR_1d / Close)
DELTA_ATR_MULT = 0.60
Q_SKEW = 0.50                   # skew applies when q_t > 0.50
GAMMA_BUY = 0.25                # unfilled-buy widening
SELL_COMPRESS = 0.80            # LIFO sell compression slope
DELTA_FLOOR = 0.010             # compressed sell target floor

# ---- capital and run settings (manual §1, D3, D6) --------------------------------------------------------------
CAPITAL = 10_000.0              # C_0 per coin (D6)
SAFE_SHARE = 0.55               # B_safe, always in USDT Earn
E_MAX = 0.45                    # grid deployment ceiling
R_EARN = 0.035                  # gate baseline (D3)
R_EARN_DIAG = 0.0               # pure-trading diagnostic, always reported side by side (D3)
EARN_RATES = (R_EARN, R_EARN_DIAG)
COST_MULTS = (1.0, 1.5)
SPLIT_HEALTHY = (0.70, 0.15, 0.15)          # (W_cf, R_op, V_alpha) when I_op >= 1.00
SPLIT_HEALTHY_NO_ALPHA = (0.70, 0.30, 0.0)  # D6: spans without perp / funding data
SPLIT_RECOVERY = (0.40, 0.60, 0.0)          # I_op < 1.00

# ---- sinking-fund unlock, Earn, gates (manual §4, §7, D3, D7) -------------------------------------------------
UNLOCK_MAX_LOTS = 3
UNLOCK_MARGIN = 1.10            # R_op >= 1.10 x L_rem
HOURS_PER_YEAR = 8760
FULL_MONTH_HOURS = 672          # D7: a month is scored when it has >= 672 scored hours
GATE_MDD = 0.25
GATE_IOP_MIN = 0.80
GATE_IOP_END = 1.00
GATE_YIELD = 0.065
GATE_STRESS_YIELD = 0.05
GATE_STRESS_MDD = 0.25
GATE_POSITIVE_MONTHS = 0.90
INFO_MDD = 0.20
INFO_YIELD = 0.08
# ---- house-money alpha pod (manual §5, R4) ---------------------------------------------------------------------
ALPHA_MIN_V = 100.0             # entry needs V_alpha >= 100 USDT and no open position
ALPHA_ER = 0.45                 # breakout needs ER14d > 0.45
ALPHA_RISK = 0.08               # R_unit = 0.08 x V_alpha_entry
ALPHA_STOP_ATR = 2.0            # initial stop 2.0 x ATR_4h
ALPHA_TRAIL_ATR = 3.0           # Chandelier 3.0 x ATR_4h on completed 4h bars
ALPHA_LEV_MAX = 3.0             # isolated leverage cap
ALPHA_SWEEP_R = 3.0             # net trade profit >= 3R ...
ALPHA_SWEEP_SHARE = 0.50        # ... sweeps 50% of it to W_cf
PERP_TAKER_FEE = 0.0005         # USD-M taker fee (same value as the Pyramid hedge), x cost_mult
PERP_MAINT_MARGIN = 0.004       # maintenance margin rate (Pyramid hedge, tier 1)
PERIODS = ("current", "temporal")   # filter snapshot; "temporal" = 2017-2021 history overrides (BNB tick 0.0001, D6)

# ---- hold-out discipline (spec README, D5) ---------------------------------------------------------------------
SEEN_START = pd.Timestamp("2021-11-22")
SEEN_END = pd.Timestamp("2025-12-15")       # rows at or after this time are hold-out, even inside calibration files
FORBIDDEN_NAME_PARTS = ("holdout", "harv_xs")


@dataclass(frozen=True)
class RegimeV3Config:
    """One frozen setting per run; hashed by content (SHA-256 of its sorted JSON). Only D3 / D6 / stress values allowed."""
    symbol: str
    capital: float = CAPITAL
    r_earn: float = R_EARN
    cost_mult: float = 1.0
    alpha_enabled: bool = True
    period: str = "current"

    def __post_init__(self):
        if not self.symbol.endswith("USDT"):
            raise ValueError(f"symbol must be a USDT pair: {self.symbol!r}")
        if self.capital <= 0:
            raise ValueError("capital must be > 0")
        if self.r_earn not in EARN_RATES:
            raise ValueError(f"r_earn must be one of {EARN_RATES} (D3), got {self.r_earn}")
        if self.cost_mult not in COST_MULTS:
            raise ValueError(f"cost_mult must be one of {COST_MULTS}, got {self.cost_mult}")
        if self.period not in PERIODS:
            raise ValueError(f"period must be one of {PERIODS}, got {self.period!r}")

    @property
    def split_healthy(self) -> tuple:
        return SPLIT_HEALTHY if self.alpha_enabled else SPLIT_HEALTHY_NO_ALPHA

    @property
    def split_recovery(self) -> tuple:
        return SPLIT_RECOVERY

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)

    def hash(self) -> str:
        return hashlib.sha256(self.to_json().encode()).hexdigest()


class HoldoutRefused(ValueError):
    """Raised when a hold-out file is requested before R5 (no committed PLAN.md given)."""


def guard_path(path: str, plan_path: Optional[str] = None) -> None:
    """Refuse hold-out file names unless an existing R5 PLAN.md is named. Checked before the file is opened."""
    base = os.path.basename(str(path)).lower()
    if any(part in base for part in FORBIDDEN_NAME_PARTS):
        if plan_path is None or not os.path.isfile(plan_path):
            raise HoldoutRefused(f"hold-out file refused before R5 (no PLAN.md): {path}")


def load_hourly(path: str, plan_path: Optional[str] = None) -> pd.DataFrame:
    """Read an hourly OHLCV CSV (Time = bar open, UTC). Without a PLAN.md, rows at or after SEEN_END are cut."""
    guard_path(path, plan_path)
    df = pd.read_csv(path)
    df["Time"] = pd.to_datetime(df["Time"], utc=True).dt.tz_localize(None)
    df = df.sort_values("Time").reset_index(drop=True)
    if plan_path is None or not os.path.isfile(plan_path):
        df = df[df["Time"] < SEEN_END].reset_index(drop=True)
        if len(df) and df["Time"].max() >= SEEN_END:
            raise HoldoutRefused("rows at or after SEEN_END survived the cut")
    return df
