"""channel_v1 R1 - frozen config (SHA-256), locked constants and the real-CSV guard. Spec docs/TREND_CHANNEL_V1_SPEC.md section 2.3.
Every constant is locked by the spec. Changing one needs a user decision and a new PLAN. No sweeps.
"""
import hashlib
import json
import math
import os
import subprocess
from dataclasses import asdict, dataclass
from typing import Optional
import pandas as pd
from grid_bot.core import filters as _filters

MODES = ("1D_PURE", "HYBRID_1D_4H")
PERIODS = ("standard", "temporal")
COST_MULTS = (1.0, 1.5)
UNIVERSE = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT")
TAKER_FEE = 0.001                 # x cost_mult; also the base-coin buy fee rate
SLIPPAGE = 0.0002                 # per side, x cost_mult
R_EARN = 0.0
CAPITAL_PER_COIN = 10_000.0
SLEEVE_SHARE = 0.30               # channel sleeve; trend sleeve 0.70
TREND_SHARE = 0.70
BREAKEVEN_MULT = 1.0030           # round-trip fee breakeven ratchet
MACRO_EXIT_MULT = 0.97
TP2_H20_MULT = 0.995
ATTEMPT = 2                      # Attempt 1 (0 trades, algebraic deadlock) is archived in reports/channel-v1-study/*_attempt1_deadlock.*
STOP_BUFFER_ATR = 0.50            # raw_stop = min(L_tau, L_tau-1) - 0.50 ATR
DELTA_MIN_ATR = 0.80              # delta_stop_0 = min(max(P_entry - raw_stop, 0.80 ATR), 1.50 ATR)
DELTA_MAX_ATR = 1.50
SWEEP_R = 2.5
SWEEP_SHARE = 0.50
GATE_CONSERVATION = 1e-9
PLAN_SUFFIX = ("reports", "channel-v1-study", "PLAN.md")


@dataclass(frozen=True)
class ChannelV1Config:
    symbols: tuple = UNIVERSE
    mode: str = "1D_PURE"
    sma_macro_days: int = 120
    er_period_days: int = 14
    er_max_threshold: float = 0.30
    adx_period_days: int = 14
    adx_max_threshold: float = 28.0
    kc_ema_days: int = 20
    kc_atr_days: int = 14
    kc_mult_lower: float = 1.75
    kc_mult_tp2: float = 1.5
    rsi_period: int = 14
    rsi_oversold_max: float = 42.0
    min_half_width_pct: float = 0.035
    max_half_width_pct: float = 0.180
    min_rr_ratio: float = 1.40
    min_mid_return_pct: float = 0.025
    risk_per_trade: float = 0.01
    w_max: float = 0.25
    max_open_positions: int = 2
    max_hold_hours: int = 240
    cost_mult: float = 1.0
    period: str = "standard"
    capital_per_coin: float = CAPITAL_PER_COIN
    sleeve_share: float = SLEEVE_SHARE

    def __post_init__(self):
        object.__setattr__(self, "symbols", tuple(self.symbols))
        if self.mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}, got {self.mode!r}")
        it = iter(UNIVERSE)                       # ordered subset of the 4 coins, 3 or 4 of them (order = rank tie-break)
        if len(self.symbols) not in (3, 4) or not all(s in it for s in self.symbols):
            raise ValueError(f"symbols must be 3 or 4 of {UNIVERSE} in that order, got {self.symbols}")
        if self.cost_mult not in COST_MULTS:
            raise ValueError(f"cost_mult must be one of {COST_MULTS}, got {self.cost_mult}")
        if self.period not in PERIODS:
            raise ValueError(f"period must be one of {PERIODS}, got {self.period!r}")
        for name in ("risk_per_trade", "w_max", "sleeve_share"):
            v = getattr(self, name)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 < v <= 1:
                raise ValueError(f"{name} must be in (0, 1], got {v!r}")
        if self.max_open_positions < 1 or self.max_hold_hours < 1:
            raise ValueError("max_open_positions and max_hold_hours must be >= 1")

    @property
    def f_taker(self) -> float:
        return TAKER_FEE * self.cost_mult

    @property
    def slippage(self) -> float:
        return SLIPPAGE * self.cost_mult

    @property
    def capital(self) -> float:
        return self.capital_per_coin * len(self.symbols) * self.sleeve_share

    def to_json(self) -> str:
        costs = {"taker_fee": TAKER_FEE, "slippage": SLIPPAGE, "r_earn": R_EARN, "breakeven_mult": BREAKEVEN_MULT,
                 "macro_exit_mult": MACRO_EXIT_MULT, "tp2_h20_mult": TP2_H20_MULT, "attempt": ATTEMPT,
                 "stop_buffer_atr": STOP_BUFFER_ATR, "delta_min_atr": DELTA_MIN_ATR, "delta_max_atr": DELTA_MAX_ATR, "sweep_r": SWEEP_R, "sweep_share": SWEEP_SHARE}
        return json.dumps({"config": asdict(self), "locked": costs}, sort_keys=True)

    def hash(self) -> str:
        return hashlib.sha256(self.to_json().encode()).hexdigest()


def exchange_filters(symbol: str, period: str = "standard") -> _filters.Filters:
    if period not in PERIODS:
        raise ValueError(f"period must be one of {PERIODS}, got {period!r}")
    return _filters.get(symbol, "current" if period == "standard" else "temporal")


# ---- real-CSV guard: only with an approved, tracked, clean reports/channel-v1-study/PLAN.md -----------------------
class CsvRefused(ValueError):
    pass


def _git(args: list, cwd: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def plan_is_approved(plan_path: Optional[str]) -> bool:
    if not plan_path or not os.path.isfile(plan_path):
        return False
    parts = os.path.normpath(os.path.abspath(plan_path)).split(os.sep)
    if tuple(parts[-3:]) != PLAN_SUFFIX:
        return False
    cwd, name = os.path.dirname(os.path.abspath(plan_path)), os.path.basename(plan_path)
    try:
        if _git(["ls-files", "--error-unmatch", name], cwd).returncode != 0:
            return False
        st = _git(["status", "--porcelain", "--", name], cwd)
    except OSError:
        return False
    return st.returncode == 0 and st.stdout.strip() == ""


def guard_path(path: str, plan_path: Optional[str] = None) -> None:
    if str(path).lower().endswith(".csv") and not plan_is_approved(plan_path):
        raise CsvRefused(f"real market CSV refused (no approved tracked clean channel PLAN.md): {path}")


def load_hourly(path: str, plan_path: Optional[str] = None) -> pd.DataFrame:
    guard_path(path, plan_path)
    df = pd.read_csv(path)
    df["Time"] = pd.to_datetime(df["Time"], utc=True).dt.tz_localize(None)
    return df.sort_values("Time").reset_index(drop=True)
