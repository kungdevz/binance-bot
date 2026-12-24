"""Harvester R3 – HarvesterConfig: one frozen setting per run; hashed by content (SHA-256 of its sorted JSON)."""
import hashlib
import json
from dataclasses import asdict, dataclass

from .tiers import CAPITAL, Tier, tier_of

STEP_GRID = {"A": (0.015, 0.025, 0.035), "B": (0.025, 0.040, 0.055)}
K_GRID = (0.0, 0.5)


@dataclass(frozen=True)
class HarvesterConfig:
    symbol: str
    step_pct: float                  # paired-sell take profit and base-lot spacing
    k: float = 0.0                   # pyramid slope of the rung weights
    capital: float = CAPITAL
    period: str = "current"          # "current" or "temporal" (2017-2021 hold-out: filter history overrides)
    maker_fee: float = 0.001
    taker_fee: float = 0.001
    delta: float = 0.0003            # maker penetration
    cost_mult: float = 1.0           # 1.5 in the stress test
    entry_min: float = -2.2          # cycle start needs entry_min <= D_ATR <= entry_max
    entry_max: float = 0.0
    profit_to_wallet: float = 0.8    # share of each lot's net profit moved to the Cash-Flow Wallet

    def __post_init__(self):
        tier_of(self.symbol)
        if self.step_pct <= 2 * self.maker_fee:
            raise ValueError("step_pct must exceed the round-trip maker fee")
        if not 0 <= self.k:
            raise ValueError("k must be >= 0")
        if self.period not in ("current", "temporal"):
            raise ValueError(f"unknown period {self.period!r}")

    @property
    def tier(self) -> Tier:
        return tier_of(self.symbol)

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)

    def hash(self) -> str:
        return hashlib.sha256(self.to_json().encode()).hexdigest()


def candidates(symbol: str, period: str = "current") -> list:
    """The 6 calibration candidates of the symbol's tier (3 step_pct x 2 K)."""
    t = tier_of(symbol).name
    return [HarvesterConfig(symbol, s, k, period=period) for s in STEP_GRID[t] for k in K_GRID]
