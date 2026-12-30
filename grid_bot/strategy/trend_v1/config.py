"""Trend v1 T1 – locked constants, run config (SHA-256 hash), spot exchange filters and the real-CSV guard.

Every constant comes from docs/TREND_FOLLOWING_V1_SPEC.md. Changing one needs a user decision first. No sweeps.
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

# ---- daily indicator windows (spec section 2) -----------------------------------------------------------------
DONCHIAN_ENTRY_DAYS = 20        # H_20d over days d-20 .. d-1
DONCHIAN_EXIT_DAYS = 10         # L_10d over days d-10 .. d-1
SMA_DAYS = 120
ER_DAYS = 14
ER_MIN = 0.30                   # entry needs ER_14d > 0.30
ATR_DAYS = 14                   # Wilder
EVAL_HOUR_UTC = 23              # evaluate at the close of the 23:00 UTC bar, execute at the 00:00 UTC open
HOURS_PER_DAY = 24

# ---- entry, sizing, exit (spec sections 3-4; used from T2) -----------------------------------------------------
ATR_STOP_MULT = 3.0             # initial stop and Chandelier distance
RISK_PER_TRADE = 0.01           # R_unit = 0.01 * E_op_t

# ---- ledger and gates (spec sections 5-6; used from T3) --------------------------------------------------------
HOURS_PER_YEAR = 8760
SPLIT_EARN_HEALTHY = (0.70, 0.30)   # (W_cf, C_op) of month-end Earn interest when E_op >= C_0
SWEEP_R = 3.0                   # sweep when Pi_net >= 3 R_unit
SWEEP_SHARE = 0.50
GATE_MDD = 0.20
GATE_MDD_STRESS = 0.22
GATE_IOP_MIN = 0.85
GATE_IOP_END = 1.00
GATE_CAGR = 0.15
GATE_CAGR_STRESS = 0.12
GATE_CALMAR = 1.00
GATE_PF = 1.60
GATE_PF_STRESS = 1.40
GATE_CONSERVATION = 1e-9

# ---- run settings (spec section 1) ----------------------------------------------------------------------------
TAKER_FEE = 0.001               # x cost_mult
SLIPPAGE = 0.0002               # per side, fixed 2 bps, x cost_mult (not the Harvester 3-term model)
R_EARN = 0.0                     # Binance TH (api.binance.th): no staking / Flexible Earn under Thai SEC rules; deployment and gate baseline
R_EARN_ALT = 0.035              # Earn engine option, tested in T3, NOT used by the study or the gates
EARN_RATES = (R_EARN, R_EARN_ALT)
COST_MULTS = (1.0, 1.5)
MODES = ("single", "portfolio", "breadth")      # "breadth": slot-capped multi-coin study (spec .kiro/specs/trend-v1-breadth); not part of LOCKED
PERIODS = ("standard", "temporal")
PORTFOLIO_SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT")
BREADTH_SYMBOLS = PORTFOLIO_SYMBOLS + ("XRPUSDT", "UNIUSDT", "NEARUSDT", "AAVEUSDT", "SUIUSDT")   # entry order of breadth mode
W_MAX_BREADTH = 0.25            # default w_max of breadth mode (outside LOCKED, so no studied hash moves)
CAPITAL_PER_COIN = 10_000.0     # C_0 = 10,000 x number of coins (single 10,000; 3 coins 30,000; 4 coins 40,000)
W_MAX = {"single": 0.95, "portfolio": 0.25}
PLAN_SUFFIX = ("reports", "trend-v1-study", "PLAN.md")

# Constants that enter the config hash (a change of any value changes every hash).
LOCKED = {
    "donchian_entry_days": DONCHIAN_ENTRY_DAYS, "donchian_exit_days": DONCHIAN_EXIT_DAYS, "sma_days": SMA_DAYS,
    "er_days": ER_DAYS, "er_min": ER_MIN, "atr_days": ATR_DAYS, "eval_hour_utc": EVAL_HOUR_UTC,
    "atr_stop_mult": ATR_STOP_MULT, "risk_per_trade": RISK_PER_TRADE, "taker_fee": TAKER_FEE, "slippage": SLIPPAGE,
    "split_earn_healthy": list(SPLIT_EARN_HEALTHY), "sweep_r": SWEEP_R, "sweep_share": SWEEP_SHARE,
    "capital_per_coin": CAPITAL_PER_COIN, "w_max": W_MAX,
}


@dataclass(frozen=True)
class TrendV1Config:
    """One frozen setting per run, hashed by content. Capital and w_max follow the mode and cannot be set."""
    mode: str = "single"
    symbols: tuple = ("BTCUSDT",)
    period: str = "standard"        # "temporal": 2017-2021 filter history overrides (BNB tickSize 0.0001)
    r_earn: float = R_EARN
    cost_mult: float = 1.0
    # Forward paper profiles only (spec .kiro/specs/trend-v1-paper R1). The defaults leave the hash of every studied config unchanged.
    risk_per_trade: float = RISK_PER_TRADE
    w_max_override: Optional[float] = None
    # Breadth study only (mode "breadth"). The defaults are "off" and leave the hash of every studied config unchanged.
    capital_override: Optional[float] = None    # C_0 of the run (breadth mode needs it)
    max_open_slots: Optional[int] = None        # cap on simultaneous long positions; None = no cap (queue order = symbol order)
    heat_cap_r: Optional[float] = None          # open-heat cap = heat_cap_r * risk_per_trade * E_op (needs max_open_slots)
    w_max_thin: Optional[float] = None          # w_max of the thin_symbols
    thin_symbols: tuple = ()

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}, got {self.mode!r}")
        object.__setattr__(self, "symbols", tuple(self.symbols))
        if self.mode == "single":
            if len(self.symbols) != 1 or not self.symbols[0].endswith("USDT"):
                raise ValueError(f"single mode needs exactly one USDT symbol, got {self.symbols}")
        elif self.mode == "breadth":
            it = iter(BREADTH_SYMBOLS)             # an ordered subset of the 9 breadth coins, 4 to 9 of them
            if not 4 <= len(self.symbols) <= len(BREADTH_SYMBOLS) or not all(s in it for s in self.symbols):
                raise ValueError(f"breadth mode needs 4 to 9 of {BREADTH_SYMBOLS} in that order, got {self.symbols}")
        else:
            it = iter(PORTFOLIO_SYMBOLS)           # an ordered subset of the 4 coins, 3 or 4 of them (order = entry order)
            if len(self.symbols) not in (3, 4) or not all(s in it for s in self.symbols):
                raise ValueError(f"portfolio mode needs 3 or 4 of {PORTFOLIO_SYMBOLS} in that order, got {self.symbols}")
        if self.period not in PERIODS:
            raise ValueError(f"period must be one of {PERIODS}, got {self.period!r}")
        if self.r_earn not in EARN_RATES:
            raise ValueError(f"r_earn must be one of {EARN_RATES}, got {self.r_earn}")
        if self.cost_mult not in COST_MULTS:
            raise ValueError(f"cost_mult must be one of {COST_MULTS}, got {self.cost_mult}")
        r = self.risk_per_trade
        if isinstance(r, bool) or not isinstance(r, (int, float)) or not math.isfinite(r) or not 0 < r <= 0.05:
            raise ValueError(f"risk_per_trade must be in (0, 0.05], got {r!r}")
        w = self.w_max_override
        if w is not None and (isinstance(w, bool) or not isinstance(w, (int, float)) or not math.isfinite(w) or not 0 < w <= 1):
            raise ValueError(f"w_max_override must be None or in (0, 1], got {w!r}")
        object.__setattr__(self, "thin_symbols", tuple(self.thin_symbols))
        extras = (self.capital_override, self.max_open_slots, self.heat_cap_r, self.w_max_thin, self.thin_symbols)
        if self.mode != "breadth":
            if any(x is not None and x != () for x in extras):
                raise ValueError("capital_override, max_open_slots, heat_cap_r, w_max_thin and thin_symbols need mode 'breadth'")
        else:
            c = self.capital_override
            if c is None or isinstance(c, bool) or not isinstance(c, (int, float)) or not math.isfinite(c) or c <= 0:
                raise ValueError(f"breadth mode needs capital_override > 0, got {c!r}")
            k = self.max_open_slots
            if k is not None and (isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= len(self.symbols)):
                raise ValueError(f"max_open_slots must be None or an int in 1..{len(self.symbols)}, got {k!r}")
            h = self.heat_cap_r
            if h is not None:
                if k is None:
                    raise ValueError("heat_cap_r needs max_open_slots (the slot ceiling)")
                if isinstance(h, bool) or not isinstance(h, (int, float)) or not math.isfinite(h) or not 0 < h <= 20:
                    raise ValueError(f"heat_cap_r must be None or in (0, 20], got {h!r}")
            wt = self.w_max_thin
            if wt is not None and (isinstance(wt, bool) or not isinstance(wt, (int, float)) or not math.isfinite(wt) or not 0 < wt <= 1):
                raise ValueError(f"w_max_thin must be None or in (0, 1], got {wt!r}")
            if (wt is None) != (len(self.thin_symbols) == 0) or not set(self.thin_symbols) <= set(self.symbols):
                raise ValueError("w_max_thin and thin_symbols go together and thin_symbols must be a subset of symbols")

    @property
    def capital(self) -> float:
        if self.capital_override is not None:
            return float(self.capital_override)
        return CAPITAL_PER_COIN * len(self.symbols)

    @property
    def w_max(self) -> float:
        if self.w_max_override is not None:
            return float(self.w_max_override)
        return W_MAX_BREADTH if self.mode == "breadth" else W_MAX[self.mode]

    def w_max_for(self, symbol: str) -> float:
        """Per-coin cap: w_max_thin for the thin_symbols, w_max otherwise."""
        return float(self.w_max_thin) if symbol in self.thin_symbols else self.w_max

    @property
    def f_taker(self) -> float:
        return TAKER_FEE * self.cost_mult

    @property
    def slippage(self) -> float:
        return SLIPPAGE * self.cost_mult

    def to_json(self) -> str:
        cfg = asdict(self)
        if cfg["risk_per_trade"] == RISK_PER_TRADE:      # hash-neutral defaults: the JSON of a studied config is byte-identical
            del cfg["risk_per_trade"]
        if cfg["w_max_override"] is None:
            del cfg["w_max_override"]
        for k in ("capital_override", "max_open_slots", "heat_cap_r", "w_max_thin"):
            if cfg[k] is None:
                del cfg[k]
        if not cfg["thin_symbols"]:
            del cfg["thin_symbols"]
        return json.dumps({"config": cfg, "locked": LOCKED}, sort_keys=True)

    def hash(self) -> str:
        return hashlib.sha256(self.to_json().encode()).hexdigest()


def exchange_filters(symbol: str, period: str = "standard") -> _filters.Filters:
    """Spot filters (step, min_qty, tick, min_notional) from the committed snapshot `grid_bot/core/spot_filters.json`."""
    if period not in PERIODS:
        raise ValueError(f"period must be one of {PERIODS}, got {period!r}")
    return _filters.get(symbol, "current" if period == "standard" else "temporal")


# ---- real-CSV guard (spec section 0, rule 2) -------------------------------------------------------------------
class CsvRefused(ValueError):
    """Raised when a real market CSV is requested without an approved, tracked, clean PLAN.md."""


def _git(args: list, cwd: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def plan_is_approved(plan_path: Optional[str]) -> bool:
    """True iff plan_path ends in reports/trend-v1-study/PLAN.md, exists, is tracked by git and has no local changes."""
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
    """Refuse any CSV unless the PLAN is approved. Checked before the file is opened."""
    if str(path).lower().endswith(".csv") and not plan_is_approved(plan_path):
        raise CsvRefused(f"real market CSV refused (no approved tracked clean PLAN.md): {path}")


def load_hourly(path: str, plan_path: Optional[str] = None) -> pd.DataFrame:
    """Read an hourly OHLCV CSV (Time = bar open, UTC) after the guard passes."""
    guard_path(path, plan_path)
    df = pd.read_csv(path)
    df["Time"] = pd.to_datetime(df["Time"], utc=True).dt.tz_localize(None)
    return df.sort_values("Time").reset_index(drop=True)
